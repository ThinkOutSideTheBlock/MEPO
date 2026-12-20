# MEPO 0.12 — Geographic Rebalancing Plan

- Scenario: `synthetic_three_zone_rebalance_7d`
- Status: `optimal`
- Objective cost: 14,892,000 Toman
- Transfer cost: 360,000 Toman
- Unmet penalty: 14,400,000 Toman
- Holding cost: 132,000 Toman
- Unmet units: 14
- Units in transit at horizon: 0

## Transfer decisions

| Lane | Departure | Arrival | Units | Transfer cost (Toman) |
|---|---:|---:|---:|---:|
| A-B | 1 | 2 | 2 | 360,000 |

## Interpretation boundary

This is an aggregate zone-period inventory flow plan. It does not assign individual physical asset IDs, route vehicles, schedule drivers, model congestion, or certify actual transfer feasibility. All scenario values must be grounded in documented data before operational use.

## Solver metadata

```json
{
  "model_name": "multi_zone_multi_period_integer_asset_rebalancing",
  "model_version": "0.12.0",
  "optimality_scope": "global_milp_optimum_for_time_expanded_multi_zone_asset_flow_model",
  "assumptions": [
    "all inventory and demand units belong to one equipment category: bilirubin_device",
    "assets are interchangeable integer units within the declared equipment category",
    "each transfer lane has a fixed travel time rounded up to whole planning periods",
    "transfers depart at the end of the departure period and arrive at the beginning of the arrival period",
    "demand is served at the beginning of each period before new departures",
    "transfer costs are linear per asset unit and lane-period capacities are hard limits",
    "unmet demand is penalized with supplied zone-period unit penalties"
  ],
  "limitations": [
    "this model does not assign individual physical asset IDs to aggregate transfer decisions",
    "this model does not route vehicles, schedule drivers or optimize tours",
    "no stochastic demand, uncertain travel time, congestion, transfer failure or loading delay is modeled",
    "demand and penalty inputs must be supplied by an analyst and are not inferred by this optimizer"
  ],
  "input_contract_version": "0.12.0",
  "input_hash": "17a8841c1d17cd58bf7f1d4af8788ddfbbb05f86df8d0bbf67937dbc14466425",
  "config_hash": "9a4808198811e99cac7bc22d986c04fc11bd80a80823c60902d01b2254456752",
  "solver_name": "scipy.optimize.milp/HiGHS",
  "solver_version": "SciPy 1.17.0; HiGHS 1.8.0",
  "termination_status": "optimal",
  "solver_gap": 0.0,
  "time_limit_seconds": 30.0,
  "random_seed": null
}
```
