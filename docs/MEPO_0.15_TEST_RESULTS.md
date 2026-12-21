# MEPO 0.15.0 — Verification Results

## Automated tests

| Command | Result |
|---|---:|
| `python -m pytest -q` | 357 passed, 0 failed, 0 skipped |

The new 0.15 regression coverage verifies that a small-capacity vehicle cannot carry a physical asset, a larger vehicle can, and the integrated MILP selects the vehicle-specific route column and reports the selected `vehicle_id` in both the route selection and asset move.

## Engineering checks

- `python -m compileall -q mepo examples scripts tests`: passed.
- Editable install: passed; `mepo.__version__` reports `0.15.0`.
- Integrated operations CLI and assembler `--help`: passed.
- Integrated JSON Schema export: 12 schemas exported.
- Synthetic heterogeneous-fleet integrated scenario: `optimal`; one existing asset moved by `LARGE-VAN`, the undersized `SMALL-VAN` was not eligible, one demand unit served and zero unmet.
- `git diff --check`: passed.

## Model scope

- One equipment category per solve; no cross-category shared vehicle capacity.
- Heterogeneous vehicle capacity, shift window, activation cost, distance cost and driver-hour cost.
- At most one route per vehicle per 24-hour planning period.
- One common depot and static deterministic travel times.
- No mid-shift reload, multiple trips per vehicle per period, driver breaks, congestion or stochastic travel.
- Route-column universe remains bounded by configured asset-lane options and moves per route.
- Optimality is scoped to the complete generated vehicle-specific route-column universe and declared deterministic assumptions.

## Interpretation

All demonstration data and costs are synthetic software fixtures. Passing tests establish implementation behavior, not actual fleet availability, road travel, operational feasibility or business economics.
