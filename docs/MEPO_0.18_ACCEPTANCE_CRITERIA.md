# MEPO 0.18 — Acceptance Criteria

## Lifecycle valuation

- [ ] Profile requires explicit acquisition, installation, useful life, residual value, annual discount rate and all monthly cost/downtime inputs.
- [ ] Boolean values are rejected as numeric inputs; useful life is a strict positive integer.
- [ ] Residual value cannot exceed acquisition plus installation cost.
- [ ] Expected downtime cannot exceed average calendar-month hours.
- [ ] Monthly discount rate is the effective monthly equivalent of annual discount rate.
- [ ] NPV uses time-zero acquisition/installation, month-end recurring costs, and terminal disposal less residual recovery.
- [ ] Zero-discount calculation reduces to undiscounted sum and arithmetic equivalent monthly cost.
- [ ] Economic straight-line depreciation is reported separately and never double-counted in NPV/objective.
- [ ] Valuation is deterministic and has a stable input calculation hash.

## Integrated model

- [ ] Empty/absent lifecycle profiles preserve 0.17 legacy capex objective and CSV behavior.
- [ ] If lifecycle mode is active, every purchase candidate has exactly one matching profile.
- [ ] Lifecycle profiles reference only known platform-owned assets.
- [ ] Candidate acquisition amount matches its registered `purchase_cost_toman`.
- [ ] Capital budget includes candidate acquisition plus installation/commissioning cash outflow.
- [ ] Lifecycle objective uses equivalent monthly cost prorated by 24-hour periods from asset availability through horizon end.
- [ ] Full acquisition capex is reported separately and is not charged again in the lifecycle objective.
- [ ] Economic depreciation is reported but excluded from the objective.
- [ ] Existing owned-asset lifecycle profiles are valuation-only; no unmodeled maintenance/retirement decision is implied.
- [ ] Objective reconciliation includes lifecycle ownership cost.
- [ ] Lifecycle fields appear in JSON Schemas and reproducible output metadata.

## Ingestion and CLI

- [ ] Optional `asset_lifecycle_profiles.csv` is accepted only with the exact published header.
- [ ] A missing or empty file preserves legacy mode; a non-empty file is hashed.
- [ ] Blank required profile values are rejected.
- [ ] Standalone lifecycle valuation CLI validates JSON input and writes a report.
- [ ] Integrated CLI exports lifecycle valuation JSON/CSV and reports capex, lifecycle cost and depreciation separately.

## Integrity

- [ ] Full test suite and both pytest entry points pass without skipped tests.
- [ ] Schema exporter and JSON Schema validation pass.
- [ ] Example integrated scenario solves with synthetic provenance.
- [ ] `git diff --check`, compileall, editable install and CLI smoke checks pass.
- [ ] Source ZIP, data pack and Git Bundle pass independent integrity checks.
- [ ] Documentation states that synthetic success is not empirical validation or an investment recommendation.
