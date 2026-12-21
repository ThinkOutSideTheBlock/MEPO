# MEPO 0.16.0 — Verification Results

## Automated tests

| Command | Result |
|---|---:|
| `python -m pytest -q --tb=short` | 375 passed, 0 failed, 0 skipped (27.65 s) |
| `pytest -q --tb=short` | 375 passed, 0 failed, 0 skipped (25.06 s) |
| Targeted routing / multi-category / ingestion subset | 30 passed (1.77 s) |

The 0.16 regression tests cover multiple categories in one MILP, category-specific demand and inventory, immutable asset category, one shared vehicle-period route limit, mixed-category route columns, compatibility filtering, common normalized load units, optional kg/m3 payload ceilings, strict dimension completeness, CSV round-trip, output schema validation and legacy single-category payloads. Direct route-level validation also rejects undeclared payload dimensions when a vehicle declares a limit and rejects absent or unsupported equipment categories for category-restricted route inputs.

## Engineering checks

- Editable installation: `python -m pip install --no-build-isolation --no-deps --editable .` passed.
- Installed package version: `mepo.__version__ == 0.16.0`.
- `python -m compileall -q mepo examples scripts tests`: passed.
- Integrated operations assembler CLI `--help`: passed.
- Integrated operations runner CLI `--help`: passed.
- Integrated schema exporter: 12 schemas exported.
- Every generated integrated schema passed `Draft202012Validator.check_schema`.
- Synthetic multi-category plan validated against `integrated_operations_plan.schema.json` with zero schema errors.
- Synthetic example build and runner: passed; 2 categories, 2 physical assets, 1 mixed-capability vehicle, 2 served demand units, 0 unmet units.
- Route load audit from serialized stop trace: maximum 2 normalized units, 13 kg and 0.800 m3; declared limits 2 units, 20 kg and 1.000 m3.
- `git diff --check`: passed.

## Synthetic demonstration boundary

The 0.16 example uses fabricated scenario inputs and costs. Its objective cost (496,666.67 Toman) is a software fixture only. It is not an observed logistics cost, marketplace outcome, profit estimate, NPV or purchase recommendation. Tests validate implementation behavior against declared assumptions; they do not validate real fleet capacity, legal/clinical compatibility, road feasibility or economics.

## Model and optimality scope

- Up to seven 24-hour periods, one common depot, static deterministic directed travel.
- At most one selected route per vehicle per period.
- Route columns are generated over configured asset-lane movement options and bounded movements per route; the exact route subproblem is limited to 18 route tasks.
- The reported `optimal` status is scoped to the complete generated route-column universe and the declared deterministic assumptions.
- Common `vehicle_load_units` must be normalized consistently across categories; weight and volume are additional cumulative limits, not a 3D packing model.
- No driver breaks, multiple separate trips per vehicle-period, mid-route reload, traffic dynamics, stochastic travel, 3D loading/packing, live dispatch or automatic calibration from the 0.4–0.6 estimators.
