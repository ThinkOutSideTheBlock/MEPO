# MEPO 0.5.0 — Acceptance Criteria

| ID | Criterion | Verification |
|---|---|---|
| C-01 | Listing exposure includes explicit decision resolution and optional P0 request link | Pydantic contract and JSON Schema |
| C-02 | Selected decision set has exactly one selected listing | Choice-set validation tests |
| C-03 | No-purchase, pending and unknown sets contain no selected listing | Contract and choice-set tests |
| C-04 | Different decision resolutions cannot be mixed inside one choice set | Choice-set validation test |
| C-05 | Pending and unknown sets are excluded, not treated as no-purchase | Estimator count/result test |
| C-06 | Estimator uses only actually displayed alternatives | Choice-set validation test |
| C-07 | A no-purchase alternative is included in each resolved choice set | Probability rows sum to one test |
| C-08 | Selected and no-purchase outcomes are both present in an estimable sample | Input boundary tests |
| C-09 | Pooled multinomial-logit likelihood and analytic gradient produce finite estimates | Synthetic recovery test |
| C-10 | Model-based covariance is available only when the information matrix is identifiable | Singular/collinear feature test |
| C-11 | Missing ETA is omitted and clearly reported, not silently imputed | Missing ETA test |
| C-12 | Observed/predicted owned, third-party and no-purchase shares sum to one | Summary contract tests |
| C-13 | Predicted choice probabilities and coefficient intervals are finite and bounded | Output contract tests |
| C-14 | Output includes provenance, input/config hashes, fit metrics, limitations and repeated-customer warning | Report tests |
| C-15 | CLI reads validated CSV and emits JSON report + probability CSV | CLI smoke test |
| C-16 | Synthetic generator is deterministic and has no market-evidence claim | Provenance/demo test |
| C-17 | All templates and JSON Schemas match canonical contracts | Contract/template/schema tests |
| C-18 | Full existing MEPO test suite remains green | `python -m pytest -q` and `pytest -q` |

## Explicit scope limits

- No causal price elasticity or price endogeneity correction.
- No correction for selective exposure or platform ranking policy.
- No nested/mixed logit, random coefficients or customer-clustered standard errors.
- No segment-specific coefficient model.
- No supplier acceptance, rejection, commission response or capacity model.
- No recommendations or marketplace claims from synthetic results.
