# MEPO 0.21 — Verification Results

## Scope

Verification covers the preventive-maintenance assignment MILP, strict CSV assembly, simulation adapter, scheduled-maintenance event path, maintenance cost attribution, reliability-rate multiplier application, all historical regression modules, schema export, synthetic end-to-end demo and package artifacts.

## Important interpretation

Test success validates software behavior under declared assumptions. It does not establish empirical maintenance effectiveness, real technician capacity, actual repair costs, or a recommended preventive-maintenance calendar. The post-maintenance failure multiplier is analyst-supplied.

## Model scope and limitations

- One preventive task per physical asset per planning horizon.
- Team capacity is shared skill-hours per day; tasks are packed sequentially by task ID from the selected team's shift start.
- `duration_hours` represents both team labor and asset downtime.
- Expected failure exposure uses a day-level approximation; the scheduled service day contributes no operating exposure to expected failure cost, which can understate failures if the asset could operate before the service start that day.
- No technician travel, parts inventory, crew breaks, stochastic rental conflicts, or automatic rescheduling of missed maintenance windows.
- The simulator applies the post-maintenance failure multiplier only after a completed maintenance window.

## Final regression execution

`pytest --collect-only -q` collected **453 tests** across 35 modules. The one-process full-suite command exceeded the execution limit in this environment, so all 35 modules were executed in 10 independent groups. Every group passed, with **453 passed, 0 failed, 0 skipped** in aggregate:

| Group | Modules | Passed |
|---|---|---:|
| New preventive-maintenance suite | `test_preventive_maintenance_scheduling.py` | 20 |
| Core contracts | `test_0_1_g_contracts.py` | 22 |
| Booking and finance | `test_booking_finance.py`, `test_booking_workflow.py` | 26 |
| Choice, generation and legacy models | `test_choice_estimation.py`, `test_data_generation.py`, `test_inventory_model.py`, `test_portfolio_model.py` | 77 |
| Demand and estimation contracts | `test_demand_estimation.py`, `test_estimation_data_contracts.py`, `test_estimation_extended_contracts.py`, `test_estimation_real_data_pipeline.py` | 39 |
| Estimation and calibration regression | `test_estimation_real_data_validator.py`, `test_estimation_templates_and_demo.py`, `test_rental_duration_estimation.py`, `test_supplier_reliability_estimation.py`, `test_temporal_calibration.py`, `test_transfer_lane_calibration.py` | 47 |
| Lifecycle and reliability | `test_asset_lifecycle_economics.py`, `test_asset_maintenance_decisions.py`, `test_asset_reliability.py`, `test_asset_reliability_maintenance_demo.py`, `test_reliability_aware_simulation.py`, `test_simulation_reliability_adapter.py` | 47 |
| Event simulation and integrated operations | `test_event_simulation.py`, `test_geographic_rebalancing.py`, `test_integrated_operations.py`, `test_integrated_operations_ingestion.py` | 96 |
| Transfer routing and multi-category fleet | `test_asset_transfer_routing.py`, `test_asset_transfer_routing_ingestion.py`, `test_multi_category_operations.py`, `test_multi_trip_fleet_scheduling.py` | 41 |
| Route oracle, routing and stochastic sourcing | `test_route_exhaustive_oracle.py`, `test_routing.py`, `test_stochastic_sourcing.py` | 38 |

A schema-regression test initially exposed a stale `event_simulation_config.schema.json`; the simulation and economics schema exporters were rerun, after which the complete affected test group passed. Both schema exporters now publish the 0.21 fields.

## Engineering verification

- `python -m compileall -q mepo examples scripts tests`: passed.
- Editable install and package version check (`0.21.0`): passed.
- Preventive-planner, scenario-assembler and simulation-assembler CLI help: passed.
- All 112 repository JSON Schemas: schema-valid; representative plan/config/report instances validate against their schemas.
- Synthetic planner-to-simulator demo: passed.
- `git diff --check`: passed.
- Source archive, Git Bundle and data-pack manifest are checked separately in the release log.
