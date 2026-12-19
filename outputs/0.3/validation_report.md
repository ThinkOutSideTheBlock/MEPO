# MEPO 0.3.1 — Validation Report

**Release:** 0.3.1  
**Model:** deterministic multi-segment asset portfolio NPV optimization  
**Data provenance:** fully synthetic software-test scenario  
**Validation date:** 2026-12-19

## 1. Execution summary

| Check | Result |
|---|---:|
| `pytest -q` | **130 passed** |
| `python -m pytest -q` | **130 passed** |
| Portfolio toy MILP | `optimal`, reported gap `0.0` |
| Portfolio exhaustive-oracle cases | 8 parameterized tiny cases passed |
| Inventory exhaustive-oracle cases | 8 parameterized tiny cases passed |
| Routing exhaustive-oracle cases | 8 parameterized tiny cases passed |
| Hand-calculated multi-segment shared-budget case | Passed; selected segment and NPV matched calculation |
| Input and result JSON Schema validation | Passed in test suite |
| Cash-flow ledger vs. objective NPV | Reconciled within test tolerance |
| Sensitivity scenarios | 18 one-factor scenarios generated |
| Editable install | Passed with `pip install --no-deps --no-build-isolation -e .` in the active environment |

A normal PEP 517 build-isolated editable install was not verified in this offline environment: pip attempted to download the pinned build dependency `setuptools==82.0.1` and failed because network access was unavailable. The same pinned setuptools version was already installed locally, and the no-build-isolation editable install succeeded. This is not evidence of a clean-network install failure; a fresh connected environment should still run the documented full installation command.

## 2. Environment

See `environment.txt` for exact package versions and solver metadata. The observed environment was Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, Pydantic 2.13.5, pytest 9.0.2 and setuptools 82.0.1. SciPy reported its bundled HiGHS version as 1.8.0.

## 3. Synthetic portfolio result

The 90-day synthetic example returned:

| Measure | Result |
|---|---:|
| Optimized modeled NPV | 7,924,618.71 Toman |
| No-new-purchase baseline NPV | 7,532,295.98 Toman |
| Incremental NPV from selected new purchase | **392,322.73 Toman** |
| Selected new purchases | 1 bilirubin device; 0 hospital beds |
| Acquisition capex | 18,000,000 Toman |
| Accepted rental units | 20 of 21 forecast units |
| Solver status / gap | `optimal` / `0.0` |

The selected bilirubin purchase has an incremental NPV equal to approximately **2.18% of its synthetic acquisition cost** under this exact scenario. Holding every other input and the terminal residual value fixed, the implied one-unit break-even acquisition cost is approximately **18,392,323 Toman**. This is a mathematical threshold for the synthetic fixture only, not a market price or purchase recommendation.

The hospital-bed owned-listing cohort remains unfulfilled, while its third-party listing cohort is fulfilled. The model does not substitute a different listing channel for a customer.

## 4. Sensitivity interpretation

Selected one-factor results:

| Shock | Incremental purchase NPV | Purchase decision |
|---|---:|---:|
| Base demand | 392,322.73 | 1 unit |
| Demand × 0.5 | 0.00 | No purchase |
| Acquisition cost × 1.2 | 0.00 | No purchase |
| Logistics cost × 1.2 | 173,072.47 | 1 unit |
| Annual discount rate 45% | 36,155.29 | 1 unit |

The synthetic investment result is therefore **thin and sensitive**. A 50% demand reduction or a 20% acquisition-cost increase removes the purchase. The one-factor analysis is not a probability model and does not capture correlated adverse conditions. Real investment review requires low/base/high and adverse joint scenarios.

## 5. Mathematical scope and audit conclusions

The 0.3.1 model is a deterministic integer MILP. It chooses time-zero owned-asset purchase quantities and cohort-level fulfilment quantities. It enforces:

- demand upper/lower bounds;
- daily owned capacity after maintenance blocks and turnaround;
- daily third-party capacity as an exogenous envelope;
- one global capital budget;
- integer purchase and fulfilment decisions.

The objective is pre-tax, unlevered, nominal management cash-flow NPV before working capital. It models capex at time zero, rental contribution at cohort start, daily carrying costs at day start and terminal residual value at horizon end. The event cash-flow ledger reconciles to the objective.

The 0.3.1 hardening fixes a sensitivity defect: a default commission sensitivity run now preserves segment-specific base commission rates. Only explicitly supplied commission sensitivity values are treated as uniform global rate shocks. A regression test covers heterogeneous segment commission rates. A hand-calculated two-segment shared-capital-budget test and a no-cross-channel-substitution test were also added.

## 6. Limitations — do not over-interpret

This validation does **not** establish real-world profitability. In particular:

1. All inputs in the portfolio example are synthetic.
2. Owned-listing and third-party-listing demand are fixed exogenous cohorts; buying more owned equipment does not create, attract or reassign demand in this model.
3. Third-party asking prices, commission rates and supplier capacity are inputs; owner participation and strategic response are not modeled.
4. The model does not optimize the platform's owned rate-card price; it consumes the whole-rental quote as an input.
5. Purchases occur only at time zero; there is no later procurement, replacement or disposal decision.
6. Existing fleet acquisition cost is treated as sunk and its terminal resale value is excluded. Its future carrying costs are included. Thus total modeled NPV is not a complete enterprise valuation; the incremental new-purchase comparison is the intended decision quantity.
7. Logistics is an expected per-rental input from observed costs or the separate routing model; the portfolio MILP does not jointly solve detailed vehicle routing.
8. The model is deterministic. It excludes customer-choice uncertainty, rental extensions, stochastic returns, stockout-driven channel substitution, taxes, debt, working capital, inflation escalation and intra-rental cash timing.

## 7. Validation decision

**Accepted as a reproducible research model for scenario analysis and controlled shadow analysis. Not accepted as an automatic purchasing rule or customer-facing pricing engine.**

Before a real purchase decision, populate the model with reconciled source data and review joint downside scenarios. The next research increment should estimate censored demand, customer channel choice and rental-duration/return distributions before adding a more ambitious integrated sourcing model.
