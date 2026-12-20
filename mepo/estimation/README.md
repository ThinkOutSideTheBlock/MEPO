# MEPO Estimation Layer

The estimation layer converts reconciled historical observations into explicit estimates used by downstream economic and optimization models.

## Implemented in 0.4.0–0.6.0

- Canonical Pydantic records for demand requests, rental episodes, listing exposures, supplier offer events, availability snapshots, assets, supplier contracts, financial transactions, costs, purchase quotes and completed logistics legs.
- Strict CSV ingestion with row-level validation errors, including optional strict-integer parsing.
- Monthly descriptive demand-arrival rates with exact Poisson confidence intervals and segment-month observation-coverage adjustment.
- Kaplan-Meier rental-duration survival estimates with right-censored active rentals.
- Pooled multinomial-logit listing-choice estimator with an explicit no-purchase option, explicit decision resolution and pending/unknown exclusion.
- Descriptive owner-offer response and fulfillment reliability rates, exact binomial confidence intervals, response latency and owner/category/location summaries.
- Synthetic-only example generators and reproducible estimation demos; the P0 real-data batch runner remains separate from the specialized choice and supplier estimators.

## Not implemented yet

- Seasonality-adjusted forecasting or causal stockout correction.
- Causal price elasticity or correction for price endogeneity, ranking policy and selective exposure (the 0.5 model is observational only).
- Causal commission/incentive response or selection correction for uncontacted owners.
- Owner-clustered uncertainty intervals, hierarchical reliability models or strategic supplier participation models.
- Repair/failure survival modelling or a full discrete-event digital twin.
- A production data integration layer.

Do not treat synthetic estimators as market estimates. Read `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`, `docs/MEPO_0.5_CHOICE_ESTIMATION.md` and `docs/MEPO_0.6_SUPPLIER_RELIABILITY.md` before preparing real data. Validate the P0 batch with `examples.estimation.validate_real_data`, run `examples.estimation.run_real_data_estimators` for the baseline estimates, run `examples.estimation.run_listing_choice_estimator` for resolved listing exposures, and run `examples.estimation.run_supplier_reliability_estimator` for actual supplier offer events.

Financial transaction rows must populate `transaction_role` (`cash_movement`, `settlement_allocation`, `revenue_recognition`, `cost_recognition`, or `adjustment`). Do not represent a commission allocation as an additional cash inflow if it is already retained from a gross customer receipt. The role records source semantics; it does not automatically make an IFRS/GAAP principal-agent judgment.


## Geographic transfer-lane calibration (0.12)

`estimate_transfer_lanes` summarizes historical `AssetTransferEventRecord` rows by equipment category and directed origin-destination pair. Completed-event travel times, non-missing recorded distances and actual-cost values have separate sample sizes and median/P90 summaries. Planned, failed and cancelled movements remain in status counts; costs recorded for failed movements remain in the cost sample, but their times are not treated as completed travel time. Unknown equipment categories are not pooled with known categories. The CLI writes a descriptive report and source SHA-256; it does not automatically create or approve `TransferLane` inputs.

```bash
python -m examples.estimation.calibrate_transfer_lanes \
  --input /path/to/asset_transfer_events.csv \
  --output-dir /path/to/lane-calibration \
  --provenance observed \
  --provenance-note "Source window and extraction rule documented"
```
