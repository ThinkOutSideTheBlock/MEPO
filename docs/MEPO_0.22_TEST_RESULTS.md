# MEPO 0.22.0 — Verification Results

## New module tests

`tests/test_condition_based_spares.py`: **26 passed**.

Coverage includes threshold and hazard behavior, fresh/stale/missing observations, trend diagnostics, strict and permissive adapters, per-asset reliability interval transformation, handoff to the existing simulator policy builder, condition-adjusted reliability CLI round-trip, supplier lead time, safety-stock preservation, shared supplier daily capacity, infeasibility, optional deferral, objective reconciliation, inventory conservation, condition CLI, spare planner CLI and schema validation.

## Full repository regression

The repository collects **479 tests across 36 modules**. All modules passed in five independent groups; this is a complete grouped regression, not a single-process full-suite run.

| Group | Modules | Passed |
|---|---|---:|
| 1 — reliability/economics | `test_asset_lifecycle_economics.py`, `test_asset_maintenance_decisions.py`, `test_asset_reliability.py`, `test_asset_reliability_maintenance_demo.py`, `test_condition_based_spares.py`, `test_preventive_maintenance_scheduling.py`, `test_reliability_aware_simulation.py`, `test_simulation_reliability_adapter.py` | 93 |
| 2 — operations/routing | `test_asset_transfer_routing.py`, `test_asset_transfer_routing_ingestion.py`, `test_geographic_rebalancing.py`, `test_integrated_operations.py`, `test_integrated_operations_ingestion.py`, `test_multi_category_operations.py`, `test_multi_trip_fleet_scheduling.py`, `test_route_exhaustive_oracle.py`, `test_routing.py`, `test_transfer_lane_calibration.py` | 110 |
| 3 — core/business | `test_0_1_g_contracts.py`, `test_booking_finance.py`, `test_booking_workflow.py`, `test_choice_estimation.py`, `test_data_generation.py`, `test_inventory_model.py`, `test_portfolio_model.py` | 125 |
| 4 — estimation/stochastic | `test_demand_estimation.py`, `test_estimation_data_contracts.py`, `test_estimation_extended_contracts.py`, `test_estimation_real_data_pipeline.py`, `test_estimation_real_data_validator.py`, `test_estimation_templates_and_demo.py`, `test_rental_duration_estimation.py`, `test_stochastic_sourcing.py`, `test_supplier_reliability_estimation.py`, `test_temporal_calibration.py` | 99 |
| 5 — event simulation | `test_event_simulation.py` | 52 |
| **Total** | **36 modules** | **479** |

Both launchers were used for regression: the groups above passed with `python -m pytest -q`, and were repeated using `pytest -q` with the same per-group boundaries. No tests failed or were skipped. The monolithic all-tests-in-one-process command can exceed the execution window in this environment; no single-process full-suite success is claimed.

## Engineering checks

- Editable install: `python -m pip install --no-build-isolation --no-deps -e .` passed; `mepo.__version__` reports `0.22.0`.
- `python -m compileall -q mepo examples scripts tests`: passed.
- All **123 JSON Schemas** passed Draft 2020-12 structural validation.
- Condition assessment, spare-aware planner and condition-adjusted reliability adapter CLI `--help`: passed.
- Synthetic end-to-end demonstration: `optimal`, two assets assessed, one purchase order, two tasks scheduled; all amounts and measurements are synthetic.
- Manifest, ZIP and Git Bundle hashes/structure are verified in the release procedure.

## Synthetic end-to-end demonstration

Command:

```bash
python -m examples.economics.run_condition_and_spares_demo
```

The example assessed two assets with current condition evidence, generated one spare-part purchase order and scheduled two maintenance tasks. Total-system-cost NPV was 217,444.67 Toman under synthetic inputs.

## Interpretation limits

- The condition-index to hazard-rate curve is an analyst assumption, not a fitted survival model.
- The short-window trend is a linear diagnostic, not RUL.
- Scaled Poisson interval endpoints are transformed baseline intervals, not refitted uncertainty intervals.
- The spare planner is deterministic; it does not model stochastic corrective spare demand or supplier unreliability.
- The objective is total resource-system cost and does not yet distinguish all procurement/holding payer responsibilities.

Passing tests validates implementation and declared constraints, not the condition index, hazard curve, supplier quotes, real maintenance outcomes or business economics.
