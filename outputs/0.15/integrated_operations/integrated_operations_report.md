# MEPO 0.14 — Integrated Multi-Period Operations Plan

- Scenario: `synthetic_integrated_two_zone_purchase_transfer_service_0_14`
- Status: `optimal`
- Category: `oxygen_concentrator`
- Planning periods: 2
- Objective net cost (Toman): 375,833
- Platform service net contribution (Toman): 0
- Purchase cost (Toman): 0
- Vehicle route cost (Toman): 275,833
- Non-vehicle transfer cost (Toman): 100,000
- Unmet demand penalty (Toman): 0
- Purchased assets: 0
- Moved assets: 1
- Served units: 1
- Unmet units: 0
- Route columns generated: 6

## Selected vehicle routes

| Period | Vehicle | Assets moved | Route cost (Toman) |
|---:|---|---:|---:|
| 1 | VAN-01 | 1 | 275,833 |

## Selected purchases

| Asset | Home zone | Available period | Cost (Toman) |
|---|---|---:|---:|

## Optimality and interpretation boundary

- candidate asset-lane movement options are capped by max_movement_options_per_period
- existing assets are available from the first planning period; available_from_period is reserved for purchase candidates
- route columns are limited by max_moves_per_route and the existing exact VRPTW task cap
- one route per vehicle per period; no driver breaks, congestion, stochastic travel or mid-route reload
- deterministic rental duration in whole periods; no stochastic duration or within-period rental start timing
- one equipment category per run; no cross-category shared vehicle capacity
- purchase candidates are enumerated inputs; no continuous procurement quantity or supplier lead-time model
- aggregate service demand is not individual-customer Listing choice and does not authorize silent substitution

## Run metadata

```json
{
  "model_name": "integrated_multi_period_asset_inventory_routing",
  "model_version": "0.15.0",
  "optimality_scope": "global MILP optimum over all generated route columns for the declared asset-lane options; each column is the exact best single-vehicle VRPTW route for its movement subset under static travel",
  "assumptions": [
    "one equipment category per run",
    "24-hour planning periods; transfers selected in period t enter destination inventory at t+1",
    "period-t demand is served from opening-of-period asset locations; same-period arrivals are not counted toward period-t service",
    "each served demand unit consumes one physical asset for the deterministic rental_duration_periods",
    "heterogeneous fleet; at most one route per vehicle per period",
    "one route column contains at most max_moves_per_route asset transfers",
    "route travel is static and deterministic; vehicle starts and ends at one common depot",
    "the configured time limit is shared by route-column generation and the integrated master MILP",
    "purchase candidate assets are platform-owned and available only at their declared availability period",
    "non_vehicle_transfer_cost_per_asset excludes vehicle/driver route costs"
  ],
  "limitations": [
    "candidate asset-lane movement options are capped by max_movement_options_per_period",
    "existing assets are available from the first planning period; available_from_period is reserved for purchase candidates",
    "route columns are limited by max_moves_per_route and the existing exact VRPTW task cap",
    "one route per vehicle per period; no driver breaks, congestion, stochastic travel or mid-route reload",
    "deterministic rental duration in whole periods; no stochastic duration or within-period rental start timing",
    "one equipment category per run; no cross-category shared vehicle capacity",
    "purchase candidates are enumerated inputs; no continuous procurement quantity or supplier lead-time model",
    "aggregate service demand is not individual-customer Listing choice and does not authorize silent substitution"
  ],
  "input_contract_version": "0.15.0",
  "input_hash": "5a433af1ac71be6e420d0ddeb50ac68cd105fbca76e85e8382837bb2438a1c22",
  "config_hash": "fef877e9e8e086fd03907c15c49217211d9120c1f3f8a5d77f4f9ee67a71f6d4",
  "solver_name": "scipy.optimize.milp",
  "solver_version": "SciPy 1.17.0; HiGHS 1.8.0",
  "termination_status": "optimal",
  "solver_gap": 0.0,
  "time_limit_seconds": 30.0,
  "random_seed": null
}
```
