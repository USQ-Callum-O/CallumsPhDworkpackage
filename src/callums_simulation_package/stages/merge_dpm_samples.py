#!/usr/bin/env python3
"""Merge the archived and resumed Fluent DPM crossing records in place."""

import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
ROW = re.compile(
    r"(?:[+-]?\d+\s+[+-]?\d+\s+[+-]?\d+\s+)?"
    r"(\(\(\s*(" + NUMBER + r"(?:\s+" + NUMBER + r"){12})\s*\)\s*([^)]+)?\))",
    re.ASCII,
)
ARCHIVE_NAME = re.compile(r"(cs_?z_?\d+mm)(?:\.dpm(?:\.\d+)?|\.\d+)", re.I)
ACTIVE_NAME = re.compile(r"cs_z_(\d+)mm\.dpm", re.I)
SAMPLE_NAME = re.compile(r"([A-Za-z0-9][A-Za-z0-9_.-]*?)\.dpm(?:\.\d+)?", re.I)
COLUMN_HEADER = "(x y z u v w diameter t parcel-mass mass n-in-parcel time flow-time)\n"


def directory_token(value):
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def archive_directory(run, attempt):
    matches = [
        samples
        for history in run.iterdir()
        if directory_token(history.name) == "resumehistory" and history.is_dir()
        for samples in (history / attempt).glob("*")
        if directory_token(samples.name) == "dpmsamples" and samples.is_dir()
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one DPM samples folder in archive attempt {attempt}; found {len(matches)}")
    return matches[0]


def read_samples(path, preamble):
    """Yield the exact row payload with a numeric key for sorting and deduplication."""
    has_header = has_data = has_text = False
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            text = line.strip()
            has_text |= bool(text)
            if "((" in text:
                match = ROW.fullmatch(text)
                if match is None:
                    raise ValueError(f"{path}:{line_number}: unrecognised DPM sample row")
                payload, values, identifier = match.groups()
                numbers = tuple(map(float, values.split()))
                if not all(map(math.isfinite, numbers)):
                    raise ValueError(f"{path}:{line_number}: non-finite DPM field")
                has_data = True
                yield numbers, (identifier or "").strip(), payload
            elif not has_data:
                has_header |= "parcel-mass" in text and "flow-time" in text
                preamble.append(line)

    if has_text and not (has_header or has_data):
        raise ValueError(f"{path}: no recognised Fluent DPM header or sample rows")


def write_station(target, archives, z, checkpoint, staging):
    records = {}
    archived_count = 0
    for source, ambiguous_alias in archives:
        for values, identifier, payload in read_samples(source, []):
            if ambiguous_alias and not math.isclose(values[2], z, abs_tol=5e-6, rel_tol=0):
                raise ValueError(f"{source}: row coordinates do not match the 60 mm station")
            if values[-1] <= checkpoint:
                key = values, identifier
                if key not in records:
                    records[key] = payload
                    archived_count += 1

    if not archived_count:
        return None

    preamble = []
    for values, identifier, payload in read_samples(target, preamble):
        if values[-1] > checkpoint:
            records.setdefault((values, identifier), payload)

    resumed_count = len(records) - archived_count
    if not resumed_count:
        raise ValueError(f"{target}: no resumed crossings after {checkpoint:g} s")
    temporary = write_merged_file(target, preamble, records, staging)
    return temporary, target, archived_count, resumed_count


def write_merged_file(target, preamble, records, staging):
    temporary = staging / target.name
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        if any("parcel-mass" in line and "flow-time" in line for line in preamble):
            stream.writelines(preamble)
            if not preamble[-1].endswith("\n"):
                stream.write("\n")
        else:
            stream.write(COLUMN_HEADER)
        for key in sorted(records, key=lambda item: (item[0][-1], item[1])):
            stream.write(records[key] + "\n")
    if target.is_file():
        temporary.chmod(stat.S_IMODE(target.stat().st_mode))
    return temporary


def merge(run, attempt, checkpoint):
    active = run / "Data_export" / "DPM_samples"
    archive = archive_directory(run, attempt)
    targets = {
        directory_token(path.stem): (path, int(match[1]) / 1000)
        for path in sorted(active.iterdir())
        if path.is_file() and (match := ACTIVE_NAME.fullmatch(path.name))
    }
    if not targets:
        raise ValueError(f"No canonical station .dpm files in {active}")

    sources = {}
    for path in sorted(archive.rglob("*")):
        match = ARCHIVE_NAME.fullmatch(path.name)
        if match is None or not path.is_file() or not path.stat().st_size:
            continue
        station = directory_token(match[1])
        ambiguous_alias = station == "csz06mm" and station not in targets
        if ambiguous_alias:
            station = "csz060mm"
        if station not in targets:
            raise ValueError(f"{path}: no matching active station file")
        sources.setdefault(station, []).append((path, ambiguous_alias))

    # Finish validating and staging every affected station before replacing any.
    # Staging is on the same filesystem so each replacement is atomic.
    with tempfile.TemporaryDirectory(prefix=".dpm-merge-", dir=active) as staging:
        outputs = []
        for station, archives in sources.items():
            target, z = targets[station]
            if target.is_symlink():
                raise ValueError(f"{target}: expected a regular station file, found a symlink")
            output = write_station(target, archives, z, checkpoint, Path(staging))
            if output is not None:
                outputs.append(output)
        if not outputs:
            raise ValueError(f"No archived crossings through {checkpoint:g} s in {archive}")
        for temporary, target, archived, resumed in outputs:
            os.replace(temporary, target)
            print(f"{target.name}: {archived + resumed:,} crossings ({archived:,} archived + {resumed:,} resumed)")


@dataclass
class SampleInterval:
    start: float | None  # Exclusive restart time. None is the initial trajectory.
    end: float | None
    files: list[tuple[str, Path, bool]]


def _match_station(path, stations):
    match = SAMPLE_NAME.fullmatch(path.name) or ARCHIVE_NAME.fullmatch(path.name)
    if match is None:
        return None
    raw = match[1]
    if raw in stations:
        return raw, False
    token = directory_token(raw)
    matches = [name for name in stations if directory_token(name) == token]
    if len(matches) == 1:
        return matches[0], False
    if len(matches) > 1:
        raise ValueError(f"{path}: ambiguous DPM station name")
    if token == "csz06mm" and "cs_z_060mm" in stations:
        return "cs_z_060mm", True
    return None


def _files(directory, stations):
    if not directory.is_dir():
        return []
    result = []
    for path in sorted(directory.iterdir()):
        matched = _match_station(path, stations)
        if matched is not None and path.is_file():
            if path.is_symlink():
                raise ValueError(f"{path}: expected a regular DPM file")
            station, alias = matched
            result.append((station, path, alias))
    return result


def _recorded_time(path, field):
    try:
        value = float(json.loads(path.read_text(encoding="utf-8"))[field])
        if not math.isfinite(value) or value < 0:
            raise ValueError("invalid flow time")
        return value
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path}: cannot read DPM restart time {field!r}") from error


def _finish_cleanup(run, receipt, active, stations):
    paths = json.loads(receipt.read_text(encoding="utf-8"))
    for value in paths:
        relative = Path(value)
        path = run / relative
        # The receipt only retires exact sample inputs after all outputs were published.
        parts = relative.parts
        permitted = (
            path.parent == active and (
                path.name == "resume_interval.json"
                or (_match_station(path, stations) and path.name not in {
                    f"{name}.dpm" for name in stations
                })
            )
        ) or (
            len(parts) == 4 and (
                parts[:2] == ("Data_export", "DPM_sample_intervals")
                or (directory_token(parts[0]) == "resumehistory"
                    and directory_token(parts[2]) == "dpmsamples")
            ) and _match_station(path, stations)
        )
        if (not permitted or relative.is_absolute() or ".." in parts
                or path.parent.resolve() != path.parent):
            raise ValueError(f"{receipt}: invalid cleanup entry {value!r}")
        path.unlink(missing_ok=True)
    receipt.unlink()


def prepare_export_merge(artifacts, sampling):
    """Resolve the recorded restart chain and identify its sample inputs."""
    run = artifacts.run_root.resolve()
    active = artifacts.dpm_samples.resolve()
    if active != run / "Data_export" / "DPM_samples":
        raise ValueError(f"Unexpected active DPM directory: {active}")
    names = [item["name"] for item in sampling["surfaces"]] + sampling.get("boundaries", [])
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) for name in names):
        raise ValueError("Invalid configured DPM station filename")
    stations = sorted(set(names))
    receipt = active.parent / ".dpm-merge-cleanup.json"
    if receipt.is_file():
        _finish_cleanup(run, receipt, active, stations)
    canonical = {active / f"{name}.dpm" for name in stations}
    active_files = _files(active, stations)
    raw_active = [path for _, path, _ in active_files if path not in canonical]

    history_folders = [path for path in run.iterdir()
                       if path.is_dir() and directory_token(path.name) == "resumehistory"]
    old_attempts = sorted(
        (attempt for history in history_folders for attempt in history.iterdir() if attempt.is_dir()),
        key=lambda path: path.name,
    )
    legacy = []
    for attempt in old_attempts:
        sources = [path for path in attempt.iterdir()
                   if path.is_dir() and directory_token(path.name) == "dpmsamples"]
        for source in sorted(sources):
            files = _files(source, stations)
            if files:
                cutoff = _recorded_time(attempt / "resume.json", "checkpoint_flow_time_s")
                metadata = source / "resume_interval.json"
                start = _recorded_time(metadata, "start_time_s") if metadata.is_file() else None
                legacy.append(SampleInterval(start, cutoff, files))

    intervals_dir = active.parent / "DPM_sample_intervals"
    intervals = []
    if intervals_dir.is_dir():
        for directory in sorted(path for path in intervals_dir.iterdir() if path.is_dir()):
            files = _files(directory, stations)
            if files:
                start = _recorded_time(directory / "resume_interval.json", "start_time_s")
                intervals.append(SampleInterval(start, None, files))
    if not (legacy or intervals or raw_active):
        return None
    active_metadata = active / "resume_interval.json"
    active_start = (
        _recorded_time(active_metadata, "start_time_s") if active_metadata.is_file()
        else legacy[-1].end if legacy else None
    )
    sources = [*legacy, SampleInterval(active_start, None, active_files), *intervals]
    return run, active, receipt, stations, sources, canonical


def merge_export_samples(plan, final_time):
    """Publish one time-sorted DPM file per station, then retire consumed shards."""
    run, active, receipt, stations, sources, canonical = plan
    if not math.isfinite(final_time) or final_time < 0:
        raise ValueError(f"Invalid exported flow time {final_time!r}")
    # Walking backwards also handles a new attempt restarted from an older checkpoint.
    upper = final_time
    windows = []
    for interval in reversed(sources):
        if interval.start is not None and interval.start > final_time:
            continue
        stop = min(upper, interval.end) if interval.end is not None else upper
        windows.append((interval, stop))
        if interval.start is not None:
            upper = min(upper, interval.start)
    windows.reverse()

    cleanup = {path for interval, _ in windows for _, path, _ in interval.files
               if path not in canonical}
    if not cleanup:
        return
    if (active / "resume_interval.json").is_file():
        cleanup.add(active / "resume_interval.json")
    active.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".dpm-merge-", dir=active) as staging_name:
        staging = Path(staging_name)
        outputs = []
        for station in stations:
            target = active / f"{station}.dpm"
            if target.is_symlink():
                raise ValueError(f"{target}: expected a regular DPM file")
            records = {}
            preamble = []
            for interval, stop in windows:
                for name, path, alias in interval.files:
                    if name != station:
                        continue
                    header = []
                    for values, identifier, payload in read_samples(path, header):
                        if alias and not math.isclose(values[2], 0.060, abs_tol=5e-6, rel_tol=0):
                            raise ValueError(f"{path}: row coordinates do not match the 60 mm station")
                        if values[-1] <= stop and (interval.start is None or values[-1] > interval.start):
                            records.setdefault((values, identifier), payload)
                    if not preamble or path == target:
                        preamble = header or preamble
            output = write_merged_file(target, preamble, records, staging)
            outputs.append((output, target, len(records)))

        for output, target, _ in outputs:
            os.replace(output, target)
        pending = staging / receipt.name
        pending.write_text(json.dumps(sorted(path.relative_to(run).as_posix() for path in cleanup)),
                           encoding="utf-8")
        os.replace(pending, receipt)
        _finish_cleanup(run, receipt, active, stations)
    for _, target, count in outputs:
        print(f"Exported {target.name}: {count:,} DPM crossings")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path, help="Simulation results directory")
    parser.add_argument("--archive-attempt", required=True, help="Directory name inside Resume_history")
    parser.add_argument("--checkpoint", required=True, type=float, help="Restart flow time in seconds")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.archive_attempt):
        parser.error("--archive-attempt must be a directory name")
    if not math.isfinite(args.checkpoint) or args.checkpoint <= 0:
        parser.error("--checkpoint must be a positive finite time")
    try:
        merge(args.run_dir.resolve(strict=True), args.archive_attempt, args.checkpoint)
    except (OSError, ValueError) as error:
        parser.exit(1, f"DPM merge failed: {error}\n")


if __name__ == "__main__":
    main()
