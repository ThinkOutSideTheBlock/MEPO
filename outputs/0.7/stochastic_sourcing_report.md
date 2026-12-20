# MEPO 0.7 — Synthetic integrated sourcing run

> Synthetic software-validation scenario only. This is not a forecast, market estimate, investment recommendation, or evidence about actual suppliers or customers.

- Status: `optimal`
- Expected NPV: 6,160,195 Toman
- CVaR shortfall: 1,355,065 Toman
- Risk-adjusted objective: 5,889,182 Toman
- No-purchase baseline expected NPV: 4,681,356 Toman
- Incremental expected NPV from selected purchases: 1,478,839 Toman
- Solver gap: 0.0
- Input SHA-256: `e5c8ba3f2167f86636a954f4408839d4d999c7e0484f8d7be467f919f62acefa`

## Owned purchase decisions

| Segment | New purchases | Expected owned fulfilled | Expected 3P fulfilled | Expected unmet |
|---|---:|---:|---:|---:|
| bilirubin_central | 1 | 4.00 | 3.50 | 3.25 |
| hospital_bed_central | 0 | 0.00 | 1.00 | 5.25 |

## Joint uncertainty states

| State | Probability | Scenario NPV | Demand | Fulfilled | Unmet |
|---|---:|---:|---:|---:|---:|
| optimistic_supply | 25.00% | 8,789,902 | 20 | 12 | 8 |
| base_supply | 50.00% | 6,102,970 | 16 | 9 | 7 |
| constrained_supply | 25.00% | 3,644,935 | 16 | 4 | 12 |

## Interpretation boundary

The scenario probabilities, joint demand/supply states, channel-specific demand, price and cost inputs are synthetic. Purchase recommendations are conditional on this fixture. The model assumes state observation before fulfilment recourse and does not substitute a customer-selected listing, change owner asking prices, or estimate causal customer/supplier response.
