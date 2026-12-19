# MEPO Estimation Layer

The estimation layer converts reconciled historical observations into explicit estimates used by downstream economic and optimization models.

## Implemented in 0.4.0

- Canonical Pydantic records for demand requests, rental episodes, listing exposures, availability snapshots, assets, supplier contracts, cost events, purchase quotes and completed logistics legs.
- Strict CSV ingestion with row-level validation errors.
- Monthly descriptive demand-arrival rates with exact Poisson confidence intervals and segment-month observation-coverage adjustment.
- Kaplan-Meier rental-duration survival estimates with right-censored active rentals.
- Synthetic-only example generator and reproducible estimation demo.
- Generic P0 real-data batch runner with metadata/provenance, coverage, cross-reference checks and standard estimation outputs.

## Not implemented yet

- Seasonality-adjusted forecasting or causal stockout correction.
- Customer choice / price elasticity.
- Supplier participation or commission response.
- Repair/failure survival modelling.
- A production data integration layer.

Do not treat synthetic estimators as market estimates. Read `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md` before preparing real data. Validate the full batch with `examples.estimation.validate_real_data`, then run `examples.estimation.run_real_data_estimators` to produce the baseline estimation report.

Financial transaction rows must populate `transaction_role` (`cash_movement`, `settlement_allocation`, `revenue_recognition`, `cost_recognition`, or `adjustment`). Do not represent a commission allocation as an additional cash inflow if it is already retained from a gross customer receipt. The role records source semantics; it does not automatically make an IFRS/GAAP principal-agent judgment.
