# MEPO 0.10.0 — Verification and Test Results

## Scope

Verification covers the 0.10 shared-physical-asset registry, owner-wide concurrent capacity, time-varying demand process, report contracts, CSV assembly, command-line execution, synthetic policy comparison, and regression coverage for earlier MEPO modules.

## Automated tests

All repository test files were executed in five independent groups because a single all-suite process has exceeded the available execution window in this environment. No test file was omitted or marked as skipped.

| Group | Test files | Result |
|---|---|---:|
| 1 | `test_0_1_g_contracts.py`, `test_booking_finance.py`, `test_booking_workflow.py`, `test_choice_estimation.py`, `test_data_generation.py`, `test_demand_estimation.py` | 67 passed |
| 2 | `test_estimation_data_contracts.py`, `test_estimation_extended_contracts.py` | 25 passed |
| 3 | `test_estimation_real_data_pipeline.py`, `test_estimation_real_data_validator.py`, `test_estimation_templates_and_demo.py`, `test_event_simulation.py` | 47 passed |
| 4 | `test_inventory_model.py`, `test_portfolio_model.py` | 68 passed |
| 5 | `test_rental_duration_estimation.py`, `test_route_exhaustive_oracle.py`, `test_routing.py`, `test_stochastic_sourcing.py`, `test_supplier_reliability_estimation.py` | 47 passed |
| **Total** | **All 19 test files** | **254 passed** |

The 0.10 event-simulation module contains 39 passing tests. It includes shared physical asset conflict checks, owner-wide capacity ceilings, temporal profile calibration, calendar occurrence denominators, CSV round-trip, reserved synthetic ID protection, report-schema validation, and common-random-number constraints.

## Additional checks

- `python -m compileall -q mepo examples/simulation scripts/export_simulation_schemas.py`: passed.
- `python scripts/export_simulation_schemas.py`: regenerated the seven simulation schemas.
- Editable package version: `0.10.0`.
- Synthetic three-policy digital-twin demo: completed, 100 replications per policy.
- Public JSON CLI: completed for three replications; generated all six documented output files. A separate one-replication `--capture-event-log` run embedded 716 events in `simulation_report.json`.
- CSV assembler CLI: generated temporary analyst CSVs from the synthetic config and round-tripped all segments, Listings, explicit physical IDs and owner shared-capacity fields without loss.
- Editable install with `python -m pip install --no-build-isolation --no-deps -e .`: passed.
- `simulation_run_report.schema.json`: validated the public CLI report.
- Temporal report: 24 hourly summaries, 7 weekday summaries, and seven exact occurrence counts summing to `horizon_days`.
- `git diff --check`: passed after final output cleanup.

## Demonstration results — synthetic only

The reproducible 100-replication example produced the following means:

| Policy | Mean delivered | Fulfilment rate | Contribution (Toman) | Unique-asset utilization | Owner capacity utilization |
|---|---:|---:|---:|---:|---:|
| `balanced_base` | 54.00 | 0.269 | 69,808,233 | 0.636 | 0.732 |
| `owned_heavy` | 62.67 | 0.312 | 99,201,886 | 0.706 | 0.731 |
| `marketplace_heavy` | 48.96 | 0.244 | 52,823,918 | 0.537 | 0.693 |

These are software-validation outputs, not observations, forecasts, asset-purchase recommendations, full profit, or investment NPV. The contribution calculation excludes purchase capex and fixed ownership lifecycle costs.

## Known limitations

1. Hour and weekday arrival multipliers define a piecewise-constant Poisson intensity. Intrahour clustering, self-exciting arrivals, holidays, event effects and endogenous demand response to availability are not implemented.
2. The simulator uses a fixed 24-hour day; daylight-saving transitions are not simulated internally. Timestamp preprocessing must document timezone and DST handling.
3. Cross-Listing deduplication works only when stable physical asset IDs are supplied. Without them, the engine creates Listing-scoped synthetic IDs, explicitly marked `synthetic_listing_scoped`.
4. A physical asset cannot be mapped to multiple service segments in one scenario. The model also assumes an owner's shared capacity is expressed in a comparable unit across all of that owner's third-party Listings; do not impose a common ceiling across incompatible units.
5. Owner shared capacity is reserved at delivery, not at supplier acceptance. Accepted-but-not-yet-delivered requests are not capacity holds.
6. Per-Listing utilization is attributional and not additive when Listings share physical assets. System-wide utilization must use `rental_asset_utilization` / unique physical assets.
7. Management contribution is not a reconciled profit statement, cash flow, or investment NPV. Purchase cost, financing, depreciation, residual value, working capital and full lifecycle ownership costs remain outside this simulator.
8. The engine is analytical; it is not a live reservation authority, transactional inventory lock, supplier portal, payment service, or road-routing/dispatch engine.

## Reproduction

```bash
python -m examples.simulation.build_synthetic_scenario
python -m examples.simulation.run_synthetic_digital_twin
python -m examples.simulation.run_simulation \
  --input data/synthetic/simulation/event_simulation_scenario_0_10.json \
  --output-dir /tmp/mepo-0.10-cli-check \
  --replications 3
python scripts/export_simulation_schemas.py
```
