# MEPO 0.8 — Synthetic robust sourcing run

> Synthetic software-validation scenario only. This is not a forecast, market estimate, investment recommendation, or evidence about actual suppliers or customers.

- Status: `optimal`
- Nominal expected NPV under robust-selected plan: 6,160,195 Toman
- Worst-case expected NPV under probability intervals: 5,645,698 Toman
- Nominal CVaR shortfall: 1,355,065 Toman
- Robust risk-adjusted objective: 5,374,685 Toman
- Nominal service violation probability: 25.00%
- Conservative robust service-violation bound: 35.00%
- Minimum system fulfilment target: 30.00%
- Maximum accepted service-failure probability: 35.00%
- No-purchase baseline expected NPV: 4,681,356 Toman
- Incremental expected NPV from selected purchases: 1,478,839 Toman
- Solver gap: 0.0
- Input SHA-256: `a8a4a101d03013e6e99a1e1ac5f9e186a13033b6c5cb07cf548551fa523ed4d4`

## Like-for-like nominal versus robust policy comparison

| Measure | Deterministic reference policy | Nominal stochastic | Distributionally robust |
|---|---:|---:|---:|
| Full-state expected NPV | 6,160,195 | 6,160,195 | 6,160,195 |
| Full-state robust expected NPV | 5,645,698 | 6,160,195 | 5,645,698 |
| Objective value | 5,374,685 | 5,889,182 | 5,374,685 |
| New bilirubin units | 1 | 1 | 1 |
| New bed units | 0 | 0 | 0 |

The deterministic reference state is `base_supply`. It is a single-state purchase policy, not a mean-state approximation.

## Owned purchase decisions

| Segment | New purchases | Expected owned fulfilled | Expected 3P fulfilled | Expected unmet |
|---|---:|---:|---:|---:|
| bilirubin_central | 1 | 4.00 | 3.50 | 3.25 |
| hospital_bed_central | 0 | 0.00 | 1.00 | 5.25 |

## Joint uncertainty states

| State | Nominal p | Worst-case q | NPV | Service rate | Meets target? | Demand | Fulfilled | Unmet |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| optimistic_supply | 25.00% | 15.00% | 8,789,902 | 60.0% | True | 20 | 12 | 8 |
| base_supply | 50.00% | 50.00% | 6,102,970 | 56.2% | True | 16 | 9 | 7 |
| constrained_supply | 25.00% | 35.00% | 3,644,935 | 25.0% | False | 16 | 4 | 12 |

## Interpretation boundary

The scenario probabilities, probability intervals, joint demand/supply states, channel-specific demand, price and cost inputs are synthetic. Purchase recommendations are conditional on this fixture. The model assumes state observation before fulfilment recourse and does not substitute a customer-selected listing, change owner asking prices, or estimate causal customer/supplier response. CVaR remains nominal-probability CVaR; the chance constraint uses a conservative sum of state upper probability bounds.
