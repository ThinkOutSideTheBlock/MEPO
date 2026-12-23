# MEPO 0.25 — Verification Results

## Operational-state module

`tests/test_operational_state_reconciliation.py`: **25 passed**.

Coverage includes physical-asset/listing cardinality, 1P/3P owner validation, active and future rental intervals, overlapping future commitments, active-rental timestamp conflicts, multiple active rentals, outsourced-service blocking, returned-pending-release blocking, closed-case non-inference, failed condition during rental, stale state thresholds, timezone awareness, future source timestamps, duplicate identifiers, referential integrity, contractor identity, deterministic input hashes, CLI contracts, and Draft 2020-12 schema validation.

## Full repository regression

The repository collects **550 tests across 39 test modules**. Every test module passed in eight independent groups. Both test launchers (`python -m pytest` and `pytest`) were used; all groups passed under both launchers.

| Group | Test modules | Passed |
|---|---|---:|
| 1 — core and business contracts | `test_0_1_g_contracts`, `test_booking_finance`, `test_booking_workflow`, `test_choice_estimation`, `test_data_generation` | 57 |
| 2 — demand and estimation contracts | `test_demand_estimation`, `test_estimation_data_contracts`, `test_estimation_extended_contracts`, `test_estimation_real_data_pipeline`, `test_estimation_real_data_validator` | 40 |
| 3 — estimation examples and calibration | `test_estimation_templates_and_demo`, `test_rental_duration_estimation`, `test_supplier_reliability_estimation`, `test_temporal_calibration`, `test_transfer_lane_calibration` | 46 |
| 4 — asset economics, reliability, and spares | `test_asset_lifecycle_economics`, `test_asset_maintenance_decisions`, `test_asset_reliability`, `test_asset_reliability_maintenance_demo`, `test_condition_based_spares`, `test_multistage_stochastic_spares` | 74 |
| 5 — routing and integrated operations | `test_asset_transfer_routing`, `test_asset_transfer_routing_ingestion`, `test_geographic_rebalancing`, `test_integrated_operations`, `test_integrated_operations_ingestion`, `test_inventory_model` | 98 |
| 6 — fleet, portfolio, and route verification | `test_multi_category_operations`, `test_multi_trip_fleet_scheduling`, `test_portfolio_model`, `test_preventive_maintenance_scheduling`, `test_route_exhaustive_oracle`, `test_routing` | 94 |
| 7 — simulation and stochastic sourcing | `test_event_simulation`, `test_reliability_aware_simulation`, `test_simulation_reliability_adapter`, `test_stochastic_sourcing`, `test_stochastic_spare_recourse` | 116 |
| 8 — operational state reconciliation | `test_operational_state_reconciliation` | 25 |
| **Total** | **39 modules** | **550** |

A single-process full-suite attempt exceeded the execution window at approximately 78%. It is not reported as a successful monolithic run. The same 550 tests passed in the grouped runs described above.

## Engineering checks

- Editable install: passed; package metadata and `mepo.__version__` report `0.25.0`.
- `python -m compileall -q mepo examples scripts tests`: passed.
- All **145 JSON Schemas** passed Draft 2020-12 structural validation.
- The 0.25 operational snapshot validated against `operational_state_snapshot.schema.json`.
- The reconciler result validated against `operational_state_reconciliation_result.schema.json`.
- Synthetic reconciliation CLI completed successfully.
- SHA-256 input fingerprint: `3b6f04f2f2b6d4e6379e87a74eda3c497c67252be974f46d75a00b4961d9340f`.
- Synthetic result: 5 physical assets; 2 available, 1 in external service, 1 rented, 1 unknown under the explicit 24-hour freshness threshold; 1 freshness diagnostic.
- The current source tree contains no Arabic-script characters in readable files and no localized-document references.

## Interpretation limits

The example is synthetic. It validates contract and state-transition mechanics only; it does not establish real asset availability, contractor turnaround, repair cost, repair quality, profitability, or service performance. Contractor actions remain outside MEPO's control boundary. The reconciler does not connect to a live ERP or marketplace service.
