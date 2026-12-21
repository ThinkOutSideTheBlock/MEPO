# MEPO 0.18 — Integrated Multi-Category Multi-Trip Asset Lifecycle Plan

- Scenario: `synthetic_lifecycle_owned_vs_3p_0_18`
- Status: `optimal`
- Categories: `oxygen_concentrator`
- Planning periods: 2
- Objective net cost (Toman): -443,623
- Platform service net contribution (Toman): 450,000
- Purchase objective charge (Toman): 0
- Purchase capex cash outflow (Toman): 1,500,000
- Lifecycle ownership cost allocated to horizon (Toman): 6,377
- Economic depreciation reported, not added to objective (Toman): 1,533
- Lifecycle mode: `equivalent_daily_ownership_cost`
- Vehicle route cost (Toman): 0
- Non-vehicle transfer cost (Toman): 0
- Unmet demand penalty (Toman): 0
- Purchased assets: 1
- Moved assets: 0
- Served units: 1
- Unmet units: 0
- Route columns generated: 0

## Selected vehicle routes

| Period | Vehicle | Trips | Categories | Assets moved | Schedule cost (Toman) |
|---:|---|---:|---|---:|---:|

## Selected purchases

| Asset | Home zone | Available period | Cost (Toman) |
|---|---|---:|---:|
| OXY-OWNED-CANDIDATE-001 | ZONE-B | 1 | 1,400,000 | 1,500,000 | 3,189 |

## Optimality and interpretation boundary

- candidate asset-lane movement options are capped by max_movement_options_per_period
- trip schedule enumeration is capped per vehicle-period; a cap breach rejects the scenario rather than solving an incomplete universe
- depot turnaround and driver rest are deterministic, sequential and non-overlapping; continuous-driving break rules are not modelled
- driver cost is charged across the paid span from first shift departure to final depot return, including intervening turnaround/rest
- existing assets are available from the first planning period; available_from_period is reserved for purchase candidates
- route columns are limited by max_moves_per_route and the existing exact VRPTW task cap
- one cost-minimal VRPTW trip route is retained for each evaluated movement subset and actual departure; alternative Pareto route-time patterns are not retained
- one complete multi-trip schedule per vehicle per period; each trip begins and ends at the common depot
- existing owned-asset acquisition is sunk in the operational objective; lifecycle profiles for existing assets are valuation-only
- economic depreciation is reported separately and is not added to the discounted cash-flow objective
- between trips, depot turnaround and declared driver rest are sequential; no continuous-driving break calendar, congestion, stochastic travel or mid-route reload
- deterministic rental duration in whole periods; no stochastic duration or within-period rental start timing
- purchase candidates are enumerated inputs; no continuous procurement quantity or supplier lead-time model
- lifecycle profiles, when supplied, convert full-life discounted ownership costs to an equivalent daily charge over the remaining planning periods
- aggregate service demand is not individual-customer Listing choice and does not authorize silent substitution

## Run metadata

```json
{
  "model_name": "integrated_multi_period_asset_inventory_routing",
  "model_version": "0.18.0",
  "optimality_scope": "global MILP optimum over the complete generated ordered vehicle-day schedule columns under the declared movement/trip bounds; each trip uses the cost-minimal deterministic VRPTW route retained for its movement subset at its actual scheduled departure under static travel",
  "assumptions": [
    "multiple equipment categories are modelled in one demand/inventory MILP",
    "all categories share vehicle-period activation and route capacity constraints",
    "vehicle category compatibility is explicit when supported_equipment_categories is populated",
    "vehicle payload load units are additive across categories; optional kg and m3 capacities are enforced along the route stop sequence",
    "24-hour planning periods; transfers selected in period t enter destination inventory at t+1",
    "period-t demand is served from opening-of-period asset locations; same-period arrivals are not counted toward period-t service",
    "each served demand unit consumes one physical asset for the deterministic rental_duration_periods",
    "heterogeneous fleet; at most one complete daily schedule per vehicle per period",
    "a daily schedule may contain up to max_trips_per_vehicle_period sequential depot-to-depot trips",
    "each individual trip contains at most max_moves_per_route asset transfers",
    "each next trip is re-optimized after the prior return plus depot turnaround and driver rest",
    "route travel is static and deterministic; vehicle starts and ends at one common depot",
    "the configured time limit is shared by route-column generation and the integrated master MILP",
    "purchase candidate assets are platform-owned and available only at their declared availability period",
    "non_vehicle_transfer_cost_per_asset excludes vehicle/driver route costs",
    "when lifecycle profiles are supplied, acquisition/installation occur at time zero and recurring profile costs are levelized through equivalent monthly/daily ownership cost",
    "lifecycle-profile depreciation is a separate straight-line management measure and is not part of the discounted cash-flow objective"
  ],
  "limitations": [
    "candidate asset-lane movement options are capped by max_movement_options_per_period",
    "trip schedule enumeration is capped per vehicle-period; a cap breach rejects the scenario rather than solving an incomplete universe",
    "depot turnaround and driver rest are deterministic, sequential and non-overlapping; continuous-driving break rules are not modelled",
    "driver cost is charged across the paid span from first shift departure to final depot return, including intervening turnaround/rest",
    "existing assets are available from the first planning period; available_from_period is reserved for purchase candidates",
    "route columns are limited by max_moves_per_route and the existing exact VRPTW task cap",
    "one cost-minimal VRPTW trip route is retained for each evaluated movement subset and actual departure; alternative Pareto route-time patterns are not retained",
    "one complete multi-trip schedule per vehicle per period; each trip begins and ends at the common depot",
    "existing owned-asset acquisition is sunk in the operational objective; lifecycle profiles for existing assets are valuation-only",
    "economic depreciation is reported separately and is not added to the discounted cash-flow objective",
    "between trips, depot turnaround and declared driver rest are sequential; no continuous-driving break calendar, congestion, stochastic travel or mid-route reload",
    "deterministic rental duration in whole periods; no stochastic duration or within-period rental start timing",
    "purchase candidates are enumerated inputs; no continuous procurement quantity or supplier lead-time model",
    "lifecycle profiles, when supplied, convert full-life discounted ownership costs to an equivalent daily charge over the remaining planning periods",
    "aggregate service demand is not individual-customer Listing choice and does not authorize silent substitution"
  ],
  "input_contract_version": "0.18.0",
  "input_hash": "05ab7a18f8a1b6833ae6d387e7638ce592f7460066f8a3f920b90c87031f7bff",
  "config_hash": "8bf555c4a96c287b168108c8944399af2c4a0d593cef3977f810a3618d966a23",
  "solver_name": "scipy.optimize.milp",
  "solver_version": "SciPy 1.17.0; HiGHS 1.8.0",
  "termination_status": "optimal",
  "solver_gap": 0.0,
  "time_limit_seconds": 30.0,
  "random_seed": null
}
```
