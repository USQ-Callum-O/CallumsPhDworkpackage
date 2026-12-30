"""Sample saved hose solutions in Fluent and combine their segment losses into one CSV."""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

from ..artifacts import RunArtifacts
from ..config import ConfigError, load_config
from ..fluent import managed_session
from .export import _write_flow_summary

DEFAULT_RUNS = (
    "sim-8-01-07.2.5-07",
    "sim-8-01-07.2.2-07",
    "sim-8-01-08.2-09",
    "sim-8-01-11-09",
    "sim-8-01-11.0.1-09",
    "sim-8-01-11.0.2-09",
    "sim-8-01-11.0.3-09",
)
STATIONS_MM = (10, *range(100, 2500, 100), 2490)
FIELDS = ("pressure_drop_pa", "darcy_friction_factor")
FILENAME = "multi_phase_hose_analysis.csv"


def _segment(start_mm: int, end_mm: int) -> dict:
    spec = {"method_name": f"z_{start_mm:04d}_{end_mm:04d}_mm"}
    for side, mm in (("start", start_mm), ("end", end_mm)):
        name = f"multiphase_z_{mm:04d}_mm"
        z = mm / 1000
        spec[f"{side}_surface"] = name
        spec[f"{side}_surface_definition"] = {"name": name, "kind": "plane", "z": z}
        spec[f"{side}_axial_position_m"] = z
    return spec


def _prepare_jobs(runs, config_dir, results_root):
    jobs = []
    for run in runs:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", run):
            raise ConfigError(f"Invalid run name: {run!r}")
        config = load_config(config_dir / f"{run}.fawkes.json")
        if config.run_name != run or config.category != "hose":
            raise ConfigError(f"{config.source}: expected hose config for {run}")
        config = replace(config, results_root=results_root)
        flow = config.export.get("flow_summary", {})
        if not all(key in flow for key in ("hydraulic_diameter_m", "dynamic_viscosity_pa_s")):
            raise ConfigError(f"{config.source}: flow summary needs diameter and viscosity")
        artifacts = RunArtifacts.from_config(config)
        case, data = artifacts.case, artifacts.data
        if not (case.is_file() and data.is_file()):
            nested = artifacts.run_root / run / "Case_and_data"
            case, data = nested / case.name, nested / data.name
        if not (case.is_file() and data.is_file()):
            raise FileNotFoundError(
                f"{run}: expected matching .cas.h5 and .dat.h5 in {artifacts.case_and_data}"
            )
        jobs.append((config, artifacts, case, data))
    return jobs


def multi_phase_hose_analysis(
    runs=DEFAULT_RUNS,
    *,
    config_dir: Path = Path("configs"),
    results_root: Path = Path("../Results"),
    output: Path | None = None,
    processors: int = 8,
    check: bool = False,
    launcher=None,
) -> Path:
    """Export 25 adjacent hose segments per simulation. Check mode only resolves inputs."""
    runs = tuple(runs)
    if not runs or len(runs) != len(set(runs)) or processors < 1:
        raise ConfigError("Supply unique run names and a positive processor count")
    results_root = Path(results_root).resolve()
    output = (
        Path(output)
        if output is not None
        else (
            results_root
            / "Hose_simulations"
            / "Hose_sim_analysis"
            / "Multi-phase analysis"
            / FILENAME
        )
    )
    jobs = _prepare_jobs(runs, Path(config_dir), results_root)
    for config, _, case, data in jobs:
        print(f"{config.run_name}\n  Case: {case}\n  Data: {data}", flush=True)
    if check:
        print(f"Input check passed. Output target: {output}")
        return output

    segments = [_segment(*pair) for pair in pairwise(STATIONS_MM)]
    header = [
        "simulation",
        *(f"{segment['method_name']}_{field}" for segment in segments for field in FIELDS),
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".hose-export-", dir=output.parent) as temp:
        scratch = Path(temp)
        staged_csv = scratch / FILENAME
        with staged_csv.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=header)
            writer.writeheader()
            for config, artifacts, case, data in jobs:
                flow = config.export["flow_summary"]
                spec = {
                    "output_filename": "segments.csv",
                    "hydraulic_diameter_m": flow["hydraulic_diameter_m"],
                    "dynamic_viscosity_pa_s": flow["dynamic_viscosity_pa_s"],
                    "pressure_field": "pressure",
                    "fluid_property_average_method": "surface-area-average",
                    **segments[0],
                    "additional_rows": segments[1:],
                }
                # The configs specify different -t values. PBS controls the count here.
                launch = replace(
                    config.launch,
                    processor_count=processors,
                    ui_mode="no_gui",
                    additional_arguments=None,
                )
                print(f"Sampling {config.run_name}", flush=True)
                with managed_session("solver", launch, launcher=launcher) as session:
                    session.settings.file.read_case(file_name=str(case))
                    session.settings.file.read_data(file_name=str(data))
                    _write_flow_summary(
                        session, config, replace(artifacts, data_export=scratch), spec
                    )
                with (scratch / "segments.csv").open(newline="", encoding="utf-8") as source:
                    records = list(csv.DictReader(source))
                if [row["method_name"] for row in records] != [
                    segment["method_name"] for segment in segments
                ]:
                    raise RuntimeError(f"{config.run_name}: unexpected segment list from exporter")
                writer.writerow(
                    {
                        "simulation": config.run_name,
                        **{
                            f"{row['method_name']}_{field}": row[field]
                            for row in records
                            for field in FIELDS
                        },
                    }
                )
                print(f"Finished {config.run_name}", flush=True)
        staged_csv.replace(output)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", nargs="+", default=DEFAULT_RUNS)
    parser.add_argument("--config-dir", type=Path, default=Path("configs"))
    parser.add_argument("--results-root", type=Path, default=Path("../Results"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--processors", type=int, default=8)
    parser.add_argument(
        "--check", action="store_true", help="Check inputs without launching Fluent"
    )
    args = parser.parse_args()
    try:
        output = multi_phase_hose_analysis(**vars(args))
    except (ConfigError, OSError, RuntimeError) as exc:
        parser.exit(1, f"Export failed: {exc}\n")
    if not args.check:
        print(f"CSV written to {output}", flush=True)


if __name__ == "__main__":
    main()
