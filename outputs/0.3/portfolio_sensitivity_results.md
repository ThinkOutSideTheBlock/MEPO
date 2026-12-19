# MEPO 0.3 — One-factor sensitivity results

**Data provenance:** synthetic scenario only. These shocks are not forecasts, market estimates, or pricing recommendations.

Each row changes one input dimension while all other scenario inputs remain at the base values. Values called `multiplier` are relative shocks; commission and discount-rate values are absolute rates.

| Dimension | Input value | Type | NPV (Toman) | Baseline no-buy NPV | Incremental NPV from purchase | New purchases | Status |
|---|---:|---|---:|---:|---:|---:|---|
| demand | 0.5 | multiplier | 7,459,840.22 | 7,459,840.22 | 0.00 | 0 | optimal |
| demand | 1 | multiplier | 7,924,618.71 | 7,532,295.98 | 392,322.73 | 1 | optimal |
| demand | 1.5 | multiplier | 8,010,201.86 | 7,617,879.13 | 392,322.73 | 1 | optimal |
| acquisition_cost | 0.8 | multiplier | 11,524,618.71 | 7,532,295.98 | 3,992,322.73 | 1 | optimal |
| acquisition_cost | 1 | multiplier | 7,924,618.71 | 7,532,295.98 | 392,322.73 | 1 | optimal |
| acquisition_cost | 1.2 | multiplier | 7,532,295.98 | 7,532,295.98 | 0.00 | 0 | optimal |
| third_party_posted_price | 0.8 | multiplier | 7,800,225.62 | 7,407,902.89 | 392,322.73 | 1 | optimal |
| third_party_posted_price | 1 | multiplier | 7,924,618.71 | 7,532,295.98 | 392,322.73 | 1 | optimal |
| third_party_posted_price | 1.2 | multiplier | 8,049,011.80 | 7,656,689.07 | 392,322.73 | 1 | optimal |
| logistics_cost | 0.8 | multiplier | 8,498,509.70 | 7,886,936.70 | 611,573.00 | 1 | optimal |
| logistics_cost | 1 | multiplier | 7,924,618.71 | 7,532,295.98 | 392,322.73 | 1 | optimal |
| logistics_cost | 1.2 | multiplier | 7,350,727.73 | 7,177,655.27 | 173,072.47 | 1 | optimal |
| commission_rate | 0.1 | absolute_rate | 7,705,616.80 | 7,313,294.06 | 392,322.73 | 1 | optimal |
| commission_rate | 0.15 | absolute_rate | 7,924,618.71 | 7,532,295.98 | 392,322.73 | 1 | optimal |
| commission_rate | 0.2 | absolute_rate | 8,143,620.63 | 7,751,297.90 | 392,322.73 | 1 | optimal |
| annual_discount_rate | 0.15 | absolute_rate | 8,401,238.28 | 7,598,416.89 | 802,821.39 | 1 | optimal |
| annual_discount_rate | 0.3 | absolute_rate | 7,924,618.71 | 7,532,295.98 | 392,322.73 | 1 | optimal |
| annual_discount_rate | 0.45 | absolute_rate | 7,510,351.41 | 7,474,196.12 | 36,155.29 | 1 | optimal |

## Interpretation rules

- Demand multipliers rescale integer cohort counts using round-half-up; they do not represent a probabilistic demand model.
- Acquisition-cost multipliers change purchase cost only; residual values are held fixed, so the shock is not a full inflation or resale-market scenario.
- Third-party price multipliers are analytical shocks to exogenous owner asking prices. MEPO does not set or alter those prices.
- Commission-rate and annual-discount-rate rows use absolute rates, not multipliers.
- A sensitivity result is conditional on the supplied channel-specific demand, capacity, prices and costs. It is not a causal estimate of how customer choice or owner participation responds.
