# MEPO 0.13.0 — Test and Verification Results

**Release candidate:** 0.13.0
**Full suite:** 329 passed, 0 failed, 0 skipped.

## Automated tests

| Command | Result | Runtime |
|---|---:|---:|
| `python -m pytest -q` | 329 passed | 19.53 s |
| `pytest -q` | 329 passed | 19.06 s |

The full suite covers historical regression tests as well as the new 0.13 tests. Added coverage includes:

- physical asset selection and uniqueness;
- aggregate inventory reconciliation;
- owner transfer authorization;
- asset pickup availability and vehicle capacity;
- finite coordinates and unique vehicle IDs;
- directed-matrix completeness and arc values;
- lane minimum time after pickup service;
- pickup/delivery same-vehicle assignment;
- daily batch limit and explicit unrouted status;
- cross-period asset-zone state updates;
- exact simulator schedule projection with pickup lock, departure and service-complete arrival;
- event-engine reservation during pickup/loading;
- direct route-output-to-event-simulator end-to-end execution;
- direct route solver rejection of boolean travel-matrix metrics;
- CSV assembler strict headers and field round-trip;
- independent small-instance route oracle regressions.

## Additional checks

- Editable install: `python -m pip install --no-build-isolation --no-deps -e .` — passed; installed version reports `0.13.0`.
- `python -m compileall -q mepo examples scripts` — passed.
- Synthetic asset-transfer scenario builder — passed.
- Asset-level routing CLI — returned `optimal`, routed 2/2 physical assets, unrouted 0.
- Assembler and runner `--help` smoke checks — passed.
- JSON Schema validation for scenario, plan and schedule — passed.
- `git diff --check` — passed.

## Scope and limitations

The 0.13 model is bounded to one equipment category, 24-hour planning periods, a homogeneous fleet, one daily route batch per vehicle, at most nine physical transfers (18 tasks) per batch, static travel times and sequential aggregate-plan/vehicle-route optimization. Asset selection is deterministic greedy rather than a jointly optimized asset-subset problem; the route infeasibility status is therefore scoped to the selected asset subset. It is not a live dispatch or integrated multi-day vehicle scheduling system.

The 0.13 toy scenario is fully synthetic. Test counts and CLI outputs demonstrate software behavior only; they do not validate actual fleet, road, owner-permission or business economics.
