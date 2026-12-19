# Changelog

## 0.3.1 — Initial repository baseline

- Inherited 0.1-G data-contract and mathematical-integrity kernel.
- Added deterministic multi-period inventory allocation model (0.2.0).
- Added deterministic multi-segment owned-asset portfolio economics model (0.3.1).
- Added audit, validation, sensitivity, and real-data collection documentation.

## Repository setup

- Consolidated the existing 0.3.1 research kernel as the initial `MEPO` repository baseline.
- Added project mission, development workflow, repository structure, and ADR-0001.

## 0.4.0 — Empirical Data Contracts & Baseline Estimation

- Added canonical Pydantic contracts and JSON Schemas for demand requests, rental episodes, listing exposures, daily availability, assets, supplier contracts, financial transactions, operational costs, logistics legs, purchase quotes, location zones, travel-time matrices, logistics capacity, rental extensions, service events, observation metadata and segment-month coverage.
- Added strict CSV ingestion with row-level validation errors and safe handling of blank optional/default fields.
- Added monthly descriptive demand-arrival rates with exact Poisson confidence intervals and explicit segment-month observed exposure days; zero-coverage months are reported as not observed rather than zero demand.
- Added Kaplan-Meier rental-duration estimates with right-censored active rentals and restricted mean duration.
- Added reproducible synthetic estimator data/demo and a real-data batch validation CLI.
- Added team-facing Persian/English data collection handoff, 16 CSV templates, JSON Schemas and observation-metadata template.
- Added explicit financial `transaction_role` semantics to distinguish cash movements from settlement allocations and accounting recognition entries.
- Required full segment-month coverage rows, including zero-request months, to prevent missing exports being read as zero demand.
- Added competing-event handling for lost/written-off rentals, common supported RMST horizons, and provenance consistency checks.
- Synthetic data remain software-validation fixtures, not market evidence.

## 0.5.0 — Customer Listing Choice Estimation

- Added explicit `decision_resolution` (`selected`, `no_purchase`, `pending`, `unknown`) and optional `request_id` to listing-exposure records. Choice-set validation requires a unique selected alternative for selected sets and no selected alternative for other resolutions.
- Added a pooled multinomial-logit estimator with an explicit no-purchase alternative; pending/unknown choice sets are excluded rather than misclassified.
- Added coefficients, odds ratios and model-based confidence intervals, fit statistics, predicted alternative probabilities, and observed/predicted owned, third-party and no-purchase shares overall and by category/location.
- Added synthetic exposure generation, an estimation demo, a reusable CSV CLI, five JSON Schemas and model acceptance tests.
- Documented the IIA, common-coefficient, non-causal, rank-endogeneity, selective-exposure and independent-choice-set limitations. Synthetic results remain software-validation fixtures, not market evidence.
