# MEPO Estimation Layer

The estimation layer converts reconciled historical observations into explicit estimates used by downstream economic and optimization models.

## Implemented in 0.4.0–0.5.0

- Canonical Pydantic records for demand requests, rental episodes, listing exposures, availability snapshots, assets, supplier contracts, cost events, purchase quotes and completed logistics legs.
- Strict CSV ingestion with row-level validation errors.
- Monthly descriptive demand-arrival rates with exact Poisson confidence intervals and segment-month observation-coverage adjustment.
- Kaplan-Meier rental-duration survival estimates with right-censored active rentals.
- Synthetic-only example generator and reproducible estimation demo.
- Generic P0 real-data batch runner with metadata/provenance, coverage, cross-reference checks and standard estimation outputs.
- Pooled multinomial-logit listing-choice estimator with an explicit no-purchase option, explicit decision resolution and pending/unknown exclusion.
- Predicted listing and no-purchase probabilities, coefficient uncertainty, fit metrics and observed/predicted owned/third-party shares.

## Not implemented yet

- Seasonality-adjusted forecasting or causal stockout correction.
- Causal price elasticity or correction for price endogeneity, ranking policy and selective exposure (the 0.5 model is observational only).
- Supplier participation or commission response.
- Repair/failure survival modelling.
- A production data integration layer.

Do not treat synthetic estimators as market estimates. Read `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md` and `docs/MEPO_0.5_CHOICE_ESTIMATION.md` before preparing real data. Validate the P0 batch with `examples.estimation.validate_real_data`, run `examples.estimation.run_real_data_estimators` for the baseline estimates, and run `examples.estimation.run_listing_choice_estimator` separately on a resolved listing-exposure CSV.

Financial transaction rows must populate `transaction_role` (`cash_movement`, `settlement_allocation`, `revenue_recognition`, `cost_recognition`, or `adjustment`). Do not represent a commission allocation as an additional cash inflow if it is already retained from a gross customer receipt. The role records source semantics; it does not automatically make an IFRS/GAAP principal-agent judgment.
