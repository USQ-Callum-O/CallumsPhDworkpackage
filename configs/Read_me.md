# Simulation configs

This folder contains the JSON configs for meshing, solving, exporting results, and plotting. Each entry gives the purpose of the case and the main change from related runs.

## Simulation 1 — Snakebite No. 6 nozzle only

1. `sim-1-12.test.json` — Baseline pressure-based run on the refined nozzle mesh for testing the split-stage workflow.
2. `sim-1-12.fawkes.json` — Fawkes version of the same refined-mesh baseline.
3. `sim-1-12-02-2.fawkes.json` — Tests a second-order density-based solver and reports axial force on the nozzle walls.
4. `sim-1-12-03-2.fawkes.json` — Starts the density-based nozzle-force run at first order before switching to second order.
5. `sim-1-30-03-2.fawkes.json` — Tests whether extending the outlet domain improves the density-based solution.
6. `sim-1-31-03-2.fawkes.json` — Tries a revised outlet geometry with local mesh refinement.

## Simulation 3 — 5 m straight hose and inlet profiles

1. `sim-3-05.test.json` — Tests the steady hose-flow setup and exports reusable profiles at 1.3, 1.7, and 4.9 m.
2. `sim-3-05.fawkes.json` — Fawkes version of the baseline profile-generation run.
3. `sim-3-04-04-05.fawkes.json` — Generates hose-flow profiles for the 60 psi case.
4. `sim-3-04-05-05.fawkes.json` — Generates hose-flow profiles for the 120 psi case.

## Simulation 4 — 500 mm hose with an imported inlet profile

1. `sim-4-04.test.json` — Tests applying the 1.3 m inlet profile from Simulation 3 to a short hose.
2. `sim-4-04-02-01.fawkes.json` — Runs the same short-hose test using the profile from the Simulation 3 results folder.

## Simulation 8 — Hose flow, humidity, and particles

### Airflow and mesh checks

1. `sim-8-02.test.json` — Tests dry-air flow through a Thomson valve and 2.5 m of hose using the Simulation 3 inlet profile.
2. `sim-8-01-02-06.fawkes.json` — Fawkes dry-air baseline for the Thomson-valve hose.
3. `sim-8-03-02-06.fawkes.json` — Duplicate of the Fawkes dry-air baseline with identical settings.
4. `sim-8-02-05-06.fawkes.json` — Coarse-mesh case for the pressure-loss mesh study.
5. `sim-8-01-05-06.fawkes.json` — Medium-mesh case for the pressure-loss mesh study.
6. `sim-8-03-05-06.fawkes.json` — Fine-mesh case for the pressure-loss mesh study.
7. `sim-8-06.test.json` — Tests the 2.5 m hose with dry air and water vapour as separate species.
8. `sim-8-01-06-06.fawkes.json` — Short, five-step Fawkes check of the humid-air solver setup.
9. `sim-8-02-06-07.fawkes.json` — Runs the humid-air case with a velocity animation to show how flow develops.
10. `sim-8-02-06.1-07.fawkes.json` — Three-step check of revised humidity settings and the animation view.
11. `sim-8-02-06.2-07.fawkes.json` — Runs the revised two-species case for comparison with the single-species model.

### Turbulence and wall roughness

1. `sim-8-01-07.1.1-07.fawkes.json` — Tests standard k-omega for humid hose flow.
2. `sim-8-01-07.1.2-07.fawkes.json` — Tests k-omega SST.
3. `sim-8-01-07.1.3-07.fawkes.json` — Tests k-omega GEKO.
4. `sim-8-01-07.2-07.fawkes.json` — Tests Transition SST with 6 µm wall roughness.
5. `sim-8-01-07.2.1-07.fawkes.json` — Smooth-wall Transition SST comparison.
6. `sim-8-01-07.2.2-07.fawkes.json` — Tests Transition SST with 6 mm wall roughness.
7. `sim-8-01-07.2.3-07.fawkes.json` — Tests Transition SST with 1.3 mm wall roughness.
8. `sim-8-01-07.2.4-07.fawkes.json` — Tests Transition SST with 0.13 mm wall roughness.
9. `sim-8-01-07.2.5-07.fawkes.json` — Tests Transition SST with the experimental wall roughness of 16 µm.
10. `sim-8-01-07.2.5.1-07.fawkes.json` — Repeats the 16 µm roughness case with the 60 psi inlet profile and corresponding outlet pressure.
11. `sim-8-01-07.2.5.2-07.fawkes.json` — Repeats the 16 µm roughness case with the 120 psi inlet profile and corresponding outlet pressure.
12. `sim-8-01-07.3-07.fawkes.json` — Tests Spalart–Allmaras.
13. `sim-8-01-07.4.1-07.fawkes.json` — Tests realizable k-epsilon with enhanced wall treatment.
14. `sim-8-02-07.4.2-07.fawkes.json` — Tests realizable k-epsilon with standard wall functions and a mesh sized for them.

### Water droplets and wall condensation

1. `sim-8-01-08-08.fawkes.json` — Models evaporating water droplets in humid air and animates the droplets with the airflow.
2. `sim-8-01-08.1-09.fawkes.json` — Adds particle sampling at cross-sections and analysis of the sampled droplets.
3. `sim-8-01-08.2-09.fawkes.json` — Adds droplet-size checks and compares airflow and droplet momentum fluxes along the 2.5 m hose.
4. `sim-8-01-08.2.1-09.fawkes.json` — Extends the droplet study to a 5 m straight hose to check where flow and friction factor stabilise.
5. `sim-8-01-08.2.1.1-09.fawkes.json` — Same 5 m droplet setup with a new solver version label.
6. `sim-8-01-09.1-07.fawkes.json` — Tests how water vapour condenses into a liquid film on the hose wall.
7. `sim-8-01-09.1.2-07.fawkes.json` — Repeats the condensation test with the wall-film energy equation disabled.
8. `sim-8-01-09.2-07.fawkes.json` — Tests wall-film startup with small first-order time steps before switching to second order.
9. `sim-8-01-09.3-07.fawkes.json` — Tests first-order time stepping with a 3 µm initial wall film.
10. `sim-8-01-09.3.1-07.fawkes.json` — Tests the 3 µm initial wall film in a shorter 1.3 m hose with second-order time stepping.

### Steel abrasive particles

1. `sim-8-01-11-09.fawkes.json` — Steel-sphere baseline with configurable particle drag and elastic wall rebounds.
2. `sim-8-01-11.0.1-09.fawkes.json` — Tests the standard 250 kg/h abrasive rate with 16 µm wall roughness.
3. `sim-8-01-11.0.2-09.fawkes.json` — Tests the upper abrasive rate of 1,250 kg/h.
4. `sim-8-01-11.0.3-09.fawkes.json` — Tests the lower abrasive rate of 100 kg/h.
5. `sim-8-01-11.0.3.1-09.fawkes.json` — Extends the injection window and runtime for the 100 kg/h case.

## Simulation 11 — Snakebite No. 7 impinging jet

1. `sim-11-01.1-0.15.test.json` — Recreates the No. 7 jet striking a plate 300 mm from the nozzle, with mesh refinement near the plate.

## Example configs

1. `hose.example.json` — Example setup for a 5 m straight hose.
2. `nozzle.example.json` — Example setup for the Snakebite No. 6 nozzle alone.
3. `nozzle_environment.example.json` — Example setup for the Snakebite No. 7 nozzle and the surrounding air.
4. `nozzle_impinging.example.json` — Example setup for the Snakebite No. 7 jet striking a plate 500 mm from the nozzle.
