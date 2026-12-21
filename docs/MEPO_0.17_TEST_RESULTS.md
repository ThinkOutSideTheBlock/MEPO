# MEPO 0.17.0 — Verification Results

## Automated tests

| Command | Result |
|---|---:|
| `python -m pytest -q --tb=short` | 385 passed, 0 failed, 0 skipped |
| `pytest -q --tb=short` | 385 passed, 0 failed, 0 skipped |

The 0.17 regression tests cover sequential multi-trip schedules, the minimum turnaround-plus-rest interval, shared multi-category vehicle capacity, no repeated movement of one physical asset within a vehicle-day schedule, activation cost charged once per day, driver-span cost through final return, backward compatibility with single-trip defaults, shift-end feasibility, schedule-column cap rejection, updated schemas, and trip provenance.

## Engineering checks

- Editable installation: passed; `mepo.__version__` reports `0.17.0`.
- `python -m compileall -q mepo examples scripts tests`: passed.
- Integrated operations assembler and runner `--help`: passed.
- Integrated operations JSON Schema export: 13 schemas exported.
- Simulation JSON Schema export: passed.
- All 88 published JSON Schema documents passed Draft 2020-12 schema self-validation.
- Synthetic integrated plan and route outputs validated against their schemas.
- Each generated simulator schedule row validated against `ScheduledAssetTransfer`.
- `git diff --check`: passed.

## Synthetic demonstration

The labelled synthetic example contains two equipment categories, two physical assets, one shared compatible vehicle, two zones, and two 24-hour periods. The resulting vehicle-day schedule includes two sequential depot-to-depot trips:

| Trip | Departure minute | Depot return minute |
|---|---:|---:|
| 1 | 480 | 595 |
| 2 | 640 | 755 |

The gap between trips is 45 minutes: 30 minutes turnaround plus 15 minutes driver rest. Both equipment-category demands are served, both assets are moved, and unmet demand is zero. The fixed vehicle activation cost is charged once for the vehicle-day; driver-hour cost is charged over the span from first departure through final depot return.

All scenario inputs, probabilities, vehicle parameters and monetary values are synthetic software fixtures. They are not operational observations, road measurements, estimates of actual platform costs, or procurement recommendations.

## Model scope and optimality boundary

- Fixed 24-hour planning periods, maximum seven periods, one common depot and maximum three trips in a vehicle-day schedule.
- Every trip is a separate depot-to-depot deterministic VRPTW route. The next trip departs after the previous depot return, the vehicle's turnaround interval, and the driver's rest interval.
- The vehicle-day schedule universe is capped. If the complete universe exceeds the configured cap or time budget, the model rejects the run instead of silently solving a truncated universe.
- For each movement subset and departure, only one cost-minimal single-trip route is retained. Alternative Pareto time/cost route patterns are not retained. Therefore `optimal` is scoped to the complete generated schedule universe and documented deterministic assumptions, not unrestricted vehicle routing.
- Turnaround and rest intervals are sequential and treated as part of the paid driver span. Analysts must confirm the actual payroll/contract treatment.
- No legal driving-hours engine, driver assignment, continuous-driving break rules, split shifts, remote staging, intermediate depots, dynamic traffic, stochastic travel, maintenance calendar, or live dispatch.
- `vehicle_load_units`, kg and m3 are additive capacity checks, not 3-D packing or clinical handling compatibility.

Passing tests validates implementation mechanics and input/output contracts, not empirical calibration or real-world operational feasibility.

## Git provenance

The source baseline was reconstructed from the available MEPO 0.16 source ZIP and its available Git bundle. That bundle itself contained a reconstructed MEPO 0.15 source baseline and the 0.16 implementation, not the original full 0.4–0.15 commit history. The 0.17 Git bundle therefore preserves the available reconstructed baseline plus the 0.16 and 0.17 commits; it must not be described as the complete original historical chain.
