# MEPO 1.0.0 — Release Verification Record

## Scope

This record covers the software implementation of roadmap increments 0.26 through 1.0 on the `feat/0.26-outsourced-service-calibration` working branch. It does not record a GitHub release, remote push, or empirical validation on live business/provider data.

## Verification results

- Package version: `1.0.0` in both `pyproject.toml` and `mepo.__version__`.
- Pytest collection: 635 test cases.
- Test execution: all 635 distinct tests passed in bounded file batches; the synthetic estimation reproducibility test was run separately and passed. No tests were left deselected in the final count.
- New 0.26–1.0 phase regression set: 33 tests passed; after the final risk-capacity contract hardening, the risk-capacity module's 9 tests also passed.
- New JSON Schema meta-validation: 42 schemas passed Draft 2020-12 schema checks (10 outsourced-service schemas and 32 research-framework schemas).
- Generated 0.26 calibration output validated against `schemas/estimation/outsourced_service_result.schema.json`.
- Generated 1.0 integrated report validated against `schemas/research_framework/mepo_1_0_report.schema.json`.
- Synthetic service fixture: 185 service cases, 72 linked-cost fixture rows and 72 cost links.
- 0.26 synthetic calibration: 192 stage/group estimates and 39 SLA group summaries.
- 1.0 synthetic integration report: six phase evidence entries; readiness `synthetic_software_verified`.
- Python compilation (`compileall`) and `git diff --check` passed at verification time.

## Important interpretation

`synthetic_software_verified` means that the bundled data exercise contracts, code paths, estimators, optimization adapters, schemas and report composition. It does not mean the framework is empirically validated, financially audited, causally identified, or approved for operational decisions.

Before empirical or operational use, MEPO needs representative, privacy-safe observed provider timelines, actual cost records with reconciled transaction/source references, asset failure/retirement histories, marketplace payer attribution, opening financial balances and chronologically held-out validation. Scenario probabilities, penalties, purchase lead times, and other analyst-supplied assumptions must be calibrated and justified.

## Git publication status

The working tree is delivered as source files and patch on top of the uploaded base history. No new Git commit, merge, tag or remote push is created by this verification record. Those repository publication actions remain with the repository owner.
