# MEPO 0.3.1 — Acceptance Criteria

| ID | Criterion | Evidence |
|---|---|---|
| AC-01 | Reject NaN, ±Inf, Boolean-as-number, negative costs, invalid durations and mismatched daily arrays | Pydantic adversarial tests |
| AC-02 | Owner-posted 3P rental price is an immutable scenario input; customer-selected channel is not reassigned | Input immutability and no-substitution tests |
| AC-03 | 1P contribution uses full platform-owned rental amount; 3P contribution uses percentage commission only | Hand-calculated finance tests |
| AC-04 | 3P gross rent collection less supplier remittance reconciles to commission; supplier payout is not double-counted | Cash-flow event test |
| AC-05 | Owned asset capacity is enforced per day through `asset_release_day_exclusive`, not merely customer return day | Turnaround-buffer test |
| AC-06 | 3P aggregate capacity is enforced per segment/day | Capacity tests and oracle |
| AC-07 | New purchases respect procurement lead time, integer bounds and total capital budget | Purchase/budget tests |
| AC-08 | NPV uses time-zero capex, discounted start-day operating cash flows, daily ownership carrying costs and terminal residual value | Hand-calculated toy case |
| AC-09 | Cash-flow event ledger reconciles to reported total NPV | Exact ledger reconciliation test |
| AC-10 | No-new-purchase baseline and incremental purchase NPV are both reported when baseline is feasible | Baseline reconciliation test |
| AC-11 | Existing acquisition cost is treated as sunk; future carrying cost is included; depreciation is not double-counted | Mathematical specification and NPV tests |
| AC-12 | Delivery-fee reporting treatment does not silently alter underlying management cash NPV | Gross vs net presentation test |
| AC-13 | Segment NPV decomposition sums to total NPV | Runtime assertion and test |
| AC-14 | Eight independent exhaustive-oracle instances reproduce the MILP objective and purchase quantity | `test_eight_independent_exhaustive_oracle_instances` |
| AC-15 | Sensitivity runs do not mutate the base scenario and each run receives a distinct input hash | Sensitivity test |
| AC-16 | Result states data provenance, assumptions, limitations, optimality scope and solver metadata | Run-metadata test |
| AC-17 | Demand channel split and third-party capacity remain fixed exogenous inputs; no supplier-price editing is performed | Model specification and input immutability test |
| AC-18 | Missing demand/cost information is not silently converted to zero; all cohort cost fields are explicit | Required Pydantic fields |
| AC-19 | `pytest -q` and `python -m pytest -q` pass | Recorded validation output |
| AC-20 | The model is described as a scenario-conditioned research result, not a production or investment guarantee | README, validation report and output provenance |

## Known scope limits (not acceptance failures)

- No stochastic scenarios, robust optimization, customer-choice estimation or supplier response.
- No multi-period purchase timing, replacement, working capital or financing instrument decisions.
- No operational booking, payment, database, marketplace or live dispatch workflow.
- No real market calibration in the synthetic benchmark.

## Additional economic-decision criteria

| ID | Criterion | Evidence |
|---|---|---|
| AC-21 | Portfolio and per-segment NPV decomposition reconciles; optimized minus no-buy equals incremental purchase NPV | Segment-sum and baseline reconciliation tests |
| AC-22 | NPV basis is explicitly labelled pre-tax, unlevered, nominal cash flow before working capital | Output schema and metadata |
| AC-23 | Cash-flow timing convention and exclusions (tax, debt, working capital, inflation, intra-rental timing) are explicit | Model specification and run assumptions |
| AC-24 | Sensitivity shocks are one-factor, do not mutate base inputs, and state multiplier versus absolute-rate semantics | Sensitivity unit tests and report |
| AC-25 | Demand scaling of indivisible rental units uses documented half-up rounding, not Python bankers' rounding | Half-unit sensitivity test |
| AC-26 | Scenario outputs include provenance and the limitation that demand channel shares and third-party capacity are fixed inputs | Run metadata and README |

## Real-decision gate (not a solver test)

MEPO 0.3 must not be used as a real purchase recommendation unless the scenario is populated with reconciled observed or calibrated data for demand (including stockouts), channel selection, supplier asking prices/capacity, purchase/setup quotes, useful life, resale value, daily carrying costs, per-rental service/risk costs, complete delivery and collection costs, payment-fee basis and a defensible discount rate. The user must review low/base/high and adverse joint scenarios. Synthetic benchmark success is not a pass for this business-data gate.


| AC-27 | Default commission sensitivity preserves segment-specific base rates; explicit commission values are labeled and applied as global uniform shocks | Regression tests with mixed segment commission rates |
| AC-28 | Multi-segment shared capital-budget decision matches hand-calculated optimum | Two-segment toy MILP test |
| AC-29 | Owned purchase decisions do not create or substitute third-party capacity for customers already in the 3P listing cohort | No-cross-channel-substitution test |
