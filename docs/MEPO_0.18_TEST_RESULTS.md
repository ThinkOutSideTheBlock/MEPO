# MEPO 0.18 — Verification Results

## Automated tests

| Command | Result |
|---|---:|
| `python -m pytest -q` | 396 passed, 0 failed, 0 skipped |
| `timeout 90s pytest -q` | 396 passed, 0 failed, 0 skipped; exit code 0 |
| Final segmented verification | 396 passed across four groups; every test module covered |

Final post-edit segmented counts: lifecycle/integrated regression 62; foundational estimation and event-simulation group 226; routing, stochastic and calibration group 103; transfer-routing ingestion 5. The same 396-test full suite had also passed through both pytest entry points. A later consolidated run exceeded the shell wrapper near completion, so the final post-edit verification was completed by independent groups.

## Engineering checks

- Editable install: passed; `mepo.__version__` reports `0.18.0`.
- `python -m compileall -q mepo examples scripts tests`: passed.
- `python -m examples.economics.value_asset_lifecycle --help`: passed.
- Integrated scenario assembler and runner CLI help: passed.
- All repository JSON Schemas: **94** validated with `Draft202012Validator.check_schema`.
- Integrated plan example validated against `integrated_operations_plan.schema.json`: passed.
- Lifecycle valuation report validated against `asset_lifecycle_valuation_report.schema.json`: passed.
- CSV round-trip for optional lifecycle profile file: passed; profile file hash is captured in `input_source_hashes`.
- `git diff --check`: passed.

## Synthetic example results

Scenario `synthetic_lifecycle_owned_vs_3p_0_18` has two planning periods, an existing third-party asset and one platform-owned purchase candidate. All values are synthetic software fixtures.

| Measure | Result |
|---|---:|
| Solver status | `optimal` |
| Platform purchase acquisition cost | 1,400,000 Toman |
| Installation/commissioning | 100,000 Toman |
| Actual capex / capital-budget consumption | 1,500,000 Toman |
| Full-life lifecycle NPV cost | 3,476,443.49 Toman |
| Equivalent monthly ownership cost | 97,052.43 Toman |
| Equivalent daily ownership cost | 3,188.65 Toman |
| Lifecycle cost charged over two active planning periods | 6,377.29 Toman |
| Economic depreciation reported, not objective cost | 1,533.23 Toman |
| Platform service contribution | 450,000 Toman |
| Integrated net objective | -443,622.71 Toman |
| Served / unmet demand units | 1 / 0 |

A sensitivity test that increases expected monthly repair cost reverses the owned-purchase preference and selects the third-party asset instead. This validates that lifecycle inputs influence the purchase decision; the values are not a real-world recommendation.

## Model interpretation boundaries

- Monthly expected repair cost and downtime are explicit analyst inputs, not fitted failure distributions.
- No inflation, tax, financing amortization, uncertain residual value, utilization-dependent wear or replacement decision is included.
- Existing owned-asset profiles are valuation-only because the integrated model does not yet optimize retirement/replacement.
- The profile's downtime opportunity cost must be reconciled against unmet-demand penalties and per-rental contribution to avoid double counting.
- Equivalent ownership cost is allocated over 24-hour planning periods from candidate availability; the full useful-life timeline is not itself optimized.
- Depreciation is a management-reporting metric and is excluded from the discounted cash-flow objective.
- Synthetic results validate software behavior, not the empirical accuracy of maintenance, repair, downtime, useful-life or residual-value assumptions.
