# MEPO 0.4.0 — Acceptance Criteria

| ID | Criterion | Verification |
|---|---|---|
| E-01 | Demand requests are one row per distinct intent and include unfulfilled demand outcomes | Pydantic contract + duplicate-ID tests |
| E-02 | Timestamps must be timezone-aware; non-finite and Boolean numeric inputs are rejected | Adversarial contract tests |
| E-03 | Rental episodes use actual delivery as duration start and actual return or censoring cutoff as end | Contract and duration tests |
| E-04 | Active rentals are right-censored, not assigned an invented return date | Kaplan-Meier hand-calculated test |
| E-05 | Demand estimates count all request outcomes, not only converted rentals | Demand aggregation tests |
| E-06 | Demand rate uses observed exposure days, not full calendar days when coverage is partial | Partial-coverage test |
| E-07 | A month with zero observed exposure returns null rate/interval, not a zero-demand estimate | Not-observed test |
| E-08 | Exact Poisson interval and 30-day rate are reproducible | Formula tests and output demo |
| E-09 | Kaplan-Meier risk sets correctly handle tied returns and censoring | Hand-calculated oracle test |
| E-10 | RMST horizon is explicit and reproducible | Duration tests |
| E-11 | Choice-set data permits at most one selected displayed listing | Choice-set validation tests |
| E-12 | All templates match canonical model fields and JSON Schemas | Template/schema consistency test |
| E-13 | CSV validation reports row-level errors, rejects duplicate columns and respects typed numeric fields | Ingestion tests |
| E-14 | Real-data validator requires the P0 package and reports optional-table gaps | CLI integration test |
| E-15 | Run metadata includes input/config hashes, provenance, assumptions, limitations and seed | Synthetic demo output check |
| E-16 | Both `pytest -q` and `python -m pytest -q` pass | Recorded validation |

## Explicit scope limits

- No causal correction for stockouts or incomplete request capture.
- No seasonal/weekday forecasting model.
- No customer-choice/price-elasticity estimation until exposure/choice-set data are available.
- No supplier participation or commission-response model.
- No informative-censoring or competing-risk model for lost/stolen equipment.
- No real-business recommendations from synthetic data.

| E-17 | P0 real-data runner validates all seven required tables, metadata, references and segment-month coverage | Pipeline integration tests |
| E-18 | Explicit competing rental outcomes are retained but excluded from simple KM and reported | Competing-event contract and pipeline tests |
| E-19 | RMST horizon cannot exceed observed follow-up; common comparison horizon is reported | Horizon boundary tests |
| E-20 | Checked-in JSON Schemas equal canonical Pydantic validation schemas | Schema export consistency test |

| E-21 | P0 coverage has an explicit segment-month row for every month in the declared window, including zero-request months | Missing-month integration test |
| E-22 | Financial transactions explicitly distinguish cash movement, settlement allocation, revenue recognition, cost recognition and adjustment | Contract/template/schema validation tests |
| E-23 | Synthetic duration horizon in provenance matches the RMST horizon reported in estimator outputs | Synthetic demo consistency test |
