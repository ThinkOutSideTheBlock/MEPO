# MEPO 0.17 — Integrated Multi-Category Multi-Trip Operations Plan

- Scenario: `synthetic_two_trip_shared_vehicle_0_17`
- Status: `optimal`
- Categories: `oxygen_concentrator, wheelchair`
- Planning periods: 2
- Objective net cost (Toman): 689,167
- Platform service net contribution (Toman): 0
- Purchase cost (Toman): 0
- Vehicle route cost (Toman): 489,167
- Non-vehicle transfer cost (Toman): 200,000
- Unmet demand penalty (Toman): 0
- Purchased assets: 0
- Moved assets: 2
- Served units: 2
- Unmet units: 0
- Route columns generated: 8

## Selected vehicle routes

| Period | Vehicle | Trips | Categories | Assets moved | Schedule cost (Toman) |
|---:|---|---:|---|---:|---:|
| 1 | MIXED-VAN-01 | 2 | oxygen_concentrator, wheelchair | 2 | 489,167 |

## Selected purchases

| Asset | Home zone | Available period | Cost (Toman) |
|---|---|---:|---:|

## Optimality and interpretation boundary

- candidate asset-lane movement options are capped by max_movement_options_per_period
- trip schedule enumeration is capped per vehicle-period; a cap breach rejects the scenario rather than solving an incomplete universe
- depot turnaround and driver rest are deterministic, sequential and non-overlapping; continuous-driving break rules are not modelled
- driver cost is charged across the paid span from first shift departure to final depot return, including intervening turnaround/rest
- existing assets are available from the first planning period; available_from_period is reserved for purchase candidates
- route columns are limited by max_moves_per_route and the existing exact VRPTW task cap
- one cost-minimal VRPTW trip route is retained for each evaluated movement subset and actual departure; alternative Pareto route-time patterns are not retained
- one complete multi-trip schedule per vehicle per period; each trip begins and ends at the common depot
- between trips, depot turnaround and declared driver rest are sequential; no continuous-driving break calendar, congestion, stochastic travel or mid-route reload
- deterministic rental duration in whole periods; no stochastic duration or within-period rental start timing
- purchase candidates are enumerated inputs; no continuous procurement quantity or supplier lead-time model
- aggregate service demand is not individual-customer Listing choice and does not authorize silent substitution

## Run metadata

```json
{
  "model_name": "integrated_multi_period_asset_inventory_routing",
  "model_version": "0.17.0",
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
    "non_vehicle_transfer_cost_per_asset excludes vehicle/driver route costs"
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
    "between trips, depot turnaround and declared driver rest are sequential; no continuous-driving break calendar, congestion, stochastic travel or mid-route reload",
    "deterministic rental duration in whole periods; no stochastic duration or within-period rental start timing",
    "purchase candidates are enumerated inputs; no continuous procurement quantity or supplier lead-time model",
    "aggregate service demand is not individual-customer Listing choice and does not authorize silent substitution"
  ],
  "input_contract_version": "0.17.0",
  "input_hash": "06d23dd71a49337caed2e78bb2adec1f99a6066645f767bcd5038130dfe6ddda",
  "config_hash": "893566a9bf8aab559dcecad65e676bb9a4ca306cd675814928bd663ea94dd180",
  "solver_name": "scipy.optimize.milp",
  "solver_version": "SciPy 1.17.0; HiGHS 1.8.0",
  "termination_status": "optimal",
  "solver_gap": 0.0,
  "time_limit_seconds": 30.0,
  "random_seed": null
}
```
