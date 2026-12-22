# MEPO 0.24 — Verification Results

## Automated regression

- Collected: **525 tests across 38 test modules**.
- `python -m pytest -q`: **525 passed, 0 failed, 0 skipped**, executed in seven independent groups because single-process runs exceeded this environment's execution window.
- `pytest -q`: **525 passed, 0 failed, 0 skipped**, independently repeated with the same seven groups.
- New 0.24 module: **20 passed**.
- The final post-open-order regression run covered all 38 test modules with both test launchers. A single-process full-suite attempt stopped at approximately 27%; it is not reported as a successful full run.

### Group breakdown (each group run separately with both launchers)

| Group | Test modules | Passed |
|---|---|---:|
| 1 | `test_0_1_g_contracts`, `test_booking_finance`, `test_booking_workflow`, `test_choice_estimation`, `test_data_generation` | 57 |
| 2 | `test_demand_estimation`, `test_estimation_data_contracts`, `test_estimation_extended_contracts`, `test_estimation_real_data_pipeline`, `test_estimation_real_data_validator` | 40 |
| 3 | `test_estimation_templates_and_demo`, `test_rental_duration_estimation`, `test_supplier_reliability_estimation`, `test_temporal_calibration`, `test_transfer_lane_calibration` | 46 |
| 4 | `test_asset_lifecycle_economics`, `test_asset_maintenance_decisions`, `test_asset_reliability`, `test_asset_reliability_maintenance_demo`, `test_condition_based_spares`, `test_multistage_stochastic_spares` | 74 |
| 5 | `test_asset_transfer_routing`, `test_asset_transfer_routing_ingestion`, `test_geographic_rebalancing`, `test_integrated_operations`, `test_integrated_operations_ingestion`, `test_inventory_model` | 98 |
| 6 | `test_multi_category_operations`, `test_multi_trip_fleet_scheduling`, `test_portfolio_model`, `test_preventive_maintenance_scheduling`, `test_route_exhaustive_oracle`, `test_routing` | 94 |
| 7 | `test_event_simulation`, `test_reliability_aware_simulation`, `test_simulation_reliability_adapter`, `test_stochastic_sourcing`, `test_stochastic_spare_recourse` | 116 |
| **Total** | **38 modules** | **525** |

## Engineering checks

- Editable install and package version `0.24.0`: passed.
- `python -m compileall -q mepo examples scripts tests`: passed.
- Multistage scenario-tree demo: `optimal`; one common day-0 regular order, with a branch-specific emergency order only on the revealed delayed-delivery branch.
- JSON scenario CLI: passed; result JSON, node-orders CSV, carried-forward-open-orders CSV, node-inventory CSV and leaf path-cost CSV written.
- All **143** published JSON Schemas passed `Draft202012Validator.check_schema`.
- Multistage scenario input validated against its JSON Schema; solver result validated against `multistage_spare_planning_result.schema.json`.
- Inventory projections include regular/emergency receipts and regular/emergency in-transit open orders at each information node. The CLI separately exports pre-horizon committed orders so a replan can reconcile pipeline state.
- Existing pending/delayed/failed purchase orders were tested: receipts and transit are carried into the new root, supplier shocks apply to pending regular orders on the nominal arrival day, failed orders create no receipt, and sunk procurement cost is not charged again.
- Expected path cost, CVaR and risk-adjusted objective reconcile; the fixed preventive-plan cost is carried on every complete leaf path.

## Interpretation

The model is a finite, analyst-authored scenario-tree policy optimizer. Non-anticipativity is enforced by representing each decision once per information node and inheriting parent decisions/state into descendants. A live rolling-horizon cycle still needs an external process to reconcile current inventory and open POs and submit a newly rooted tree each day.

The emergency supplier is assumed dependable, preventive-maintenance timing is fixed, parts cannot be transferred between locations, and probabilities are not learned automatically. All demonstrations are synthetic and validate software behaviour only; they do not validate real supplier reliability or economics.
