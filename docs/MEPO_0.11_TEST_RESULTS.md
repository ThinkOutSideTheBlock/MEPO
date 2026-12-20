# MEPO 0.11.0 — Verification Results

## Scope

Verification covers the complete repository test suite (all 20 test modules), the new temporal estimator, the calibration bundle, KM duration sampling inside the discrete-event engine, CSV/JSON assembly, command-line interfaces, and generated JSON Schemas.

## Automated tests

`python -m pytest --collect-only -q` collected **276 tests**. After the final calibration-provenance changes, the full command `python -m pytest -q` passed all 276 tests in **21.79 seconds**. Earlier grouped runs were also used to isolate longer-running suites during development:

| Group | Test modules | Passed |
|---|---|---:|
| 1 | `test_0_1_g_contracts.py`, `test_booking_finance.py`, `test_booking_workflow.py`, `test_choice_estimation.py`, `test_data_generation.py` | 57 |
| 2 | `test_demand_estimation.py`, `test_estimation_data_contracts.py`, `test_estimation_extended_contracts.py`, `test_estimation_real_data_pipeline.py`, `test_estimation_real_data_validator.py` | 40 |
| 3 | `test_estimation_templates_and_demo.py`, `test_event_simulation.py`, `test_inventory_model.py`, `test_portfolio_model.py`, `test_rental_duration_estimation.py` | 116 |
| 4 | `test_route_exhaustive_oracle.py`, `test_routing.py`, `test_stochastic_sourcing.py`, `test_supplier_reliability_estimation.py`, `test_temporal_calibration.py` | 63 |
| **Total** | **20 modules** | **276** |

The 0.11 temporal calibration plus event-simulation integration subset passed **61 tests** in one run. The final full-suite run completed in one process with a clean exit; the grouped table above records the previously verified module-level breakdown.

## Engineering checks

- `python -m compileall -q mepo examples scripts tests`: passed.
- Editable install with `python -m pip install --no-build-isolation --no-deps -e .`: passed.
- `git diff --check`: passed.
- CLI `--help` for calibration, simulation-config assembly and simulation runner: passed.
- Estimation and simulation JSON Schema exporters: passed (32 estimation schemas and 11 simulation schemas).
- Generated synthetic simulation config, single-run report, and three-policy comparison report validated against their published JSON Schemas: passed.

## Synthetic demonstrations

- Three policy configurations, 100 replications each, deterministic base seed `20261220`, common random numbers enabled.
- A Listing-level synthetic Kaplan–Meier curve was included in the synthetic scenario to exercise empirical-duration sampling; it is labelled synthetic in the source note.
- Eight-replication CLI run and one-replication event-log run both completed.
- All synthetic amounts, arrival profiles, KM values, asset counts, supplier probabilities and outcomes are software fixtures, not observed marketplace evidence or buying recommendations.

## Important interpretation boundaries

- Temporal calibration is a regularized multiplicative Poisson main-effects model. A non-converged fit is provisional and is rejected on application unless explicitly allowed. Zero-request groups have a zero baseline for the covered window and unestimated neutral temporal multipliers.
- Repeated DST fall-back local hours are covered in the historical estimator, but DST clock changes are not simulated in the event engine; simulation days remain 24 fixed hours.
- Kaplan–Meier residual survival after observed support is not extrapolated. A draw in residual mass remains unresolved and occupies the resource through the simulation horizon.
- Simple KM profiles exclude competing terminal events and assume non-informative censoring.
- Service zones are fixed anchors; cross-zone transfers, time-dependent travel and rebalancing are not implemented.
- Tests establish software contract and algorithm behavior on fixtures; they do not establish empirical fit or operational validity on real data.
