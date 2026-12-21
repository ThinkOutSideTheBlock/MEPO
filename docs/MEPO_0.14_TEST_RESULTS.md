# MEPO 0.14.0 — Verification Results

## Automated tests

The complete repository test suite was executed after the final model, schema and contract changes.

| Command | Result | Runtime |
|---|---:|---:|
| `python -m pytest -q` | 356 passed, 0 failed, 0 skipped | 23.73 s |
| `pytest -q` | 356 passed, 0 failed, 0 skipped | 24.95 s |

New MEPO 0.14 coverage is in `test_integrated_operations.py` and `test_integrated_operations_ingestion.py` (27 tests across the new modules), in addition to the prior 0.13 regression suite. It includes:

- joint purchase-vs-transfer-vs-service decisions;
- purchase activation in a declared period;
- asset inventory flow and multi-period move → rental → move sequence;
- existing in-progress rental at the planning-horizon boundary;
- strict exclusive pickup-service completion bound, including equality at the boundary;
- mandatory per-asset net platform contribution in the service-vs-purchase objective;
- rentals that remain active beyond the planning horizon;
- movement blocked while a rental is active;
- owner-wide and lane-period transfer limits, including multiple moves in one route;
- homogeneous fleet and vehicle route-column limits;
- route-column task-set completeness and strict optimality status;
- global shared wall-clock budget and positive MIP-gap interpretation;
- independent small-instance policy enumeration;
- objective cost reconciliation against the solver objective;
- strict CSV headers, source SHA-256 fingerprints, duplicate directed-arc rejection, Boolean parsing and field round-trip;
- JSON Schema validation for the integrated plan.

## Engineering checks

- `python -m compileall -q mepo examples scripts tests`: passed.
- Editable install with `python -m pip install --no-build-isolation --no-deps -e .`: passed; package reports version `0.14.0`.
- `git diff --check`: passed after final cleanup.
- Integrated assembler and runner `--help`: passed.
- `PYTHONPATH=. python scripts/export_integrated_operations_schemas.py`: exported 12 schemas.
- Synthetic two-zone integrated solve: `optimal`; one existing asset moved, no purchase, one demand unit served, zero unmet units.
- Integrated plan JSON validated against `integrated_operations_plan.schema.json`.
- Every projected schedule row validated against `ScheduledAssetTransfer`.
- CSV-to-JSON assembler-to-MILP path is covered by round-trip tests and an additional CLI smoke run.
- `available_until_min` is an exclusive upper bound on pickup-service completion; equality is rejected.

## Synthetic demonstration result

The toy fixture's objective is 375,833.33 Toman, decomposed into 275,833.33 vehicle route cost and 100,000 non-vehicle lane cost. It moves one existing owned asset from `ZONE-A` to `ZONE-B` in period 1 and serves one unit of demand in period 2. No purchase candidate is selected. All inputs and amounts are synthetic software fixtures, not observed market data or a business recommendation.

## Important interpretation boundaries

- Exact optimality is limited to the complete generated candidate route-column universe, one category, short 24-hour periods and the deterministic assumptions.
- Route-column generation and the integrated master MILP share the configured wall-clock time limit. If a route subset is not certified optimal/infeasible, the model aborts instead of silently omitting that column.
- A non-zero MIP gap is disclosed and is not reported as proof of the exact mathematical optimum.
- Transfers selected in period `t` enter destination stock at the opening of `t+1`; they cannot serve period-`t` demand.
- Existing rentals at the planning-horizon boundary are represented by `initial_occupied_until_period`; terminal balances retain rental occupation that crosses the horizon.
- The model is not a live dispatch, booking, purchase-order or payment system. It does not estimate real purchase economics or road costs.
