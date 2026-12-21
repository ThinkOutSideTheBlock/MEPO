# MEPO 0.16.0 — Multi-Category Shared-Fleet Integrated Optimization

## Purpose

MEPO 0.16 extends the bounded integrated multi-period operations MILP from one equipment category per solve to multiple categories in one solve. All categories compete for the same vehicle-period route capacity. A physical asset remains tied to its own equipment category and can serve only demand for that category.

The model jointly selects, within its declared bounded candidate universe:

- discrete platform-owned purchase candidates;
- physical-asset rental starts and category-specific zone-period service;
- asset movements between directed lanes;
- vehicle-specific route columns containing paired pickup/delivery tasks;
- unmet demand by equipment category, service zone and period.

It remains an analytical decision model, not a booking, dispatch, or marketplace execution system.

## Sets and input dimensions

- `C`: equipment categories.
- `Z`: service zones.
- `T`: daily planning periods (1–7).
- `A`: unique physical assets; each asset belongs to exactly one category.
- `V`: heterogeneous vehicles.
- `L`: directed transfer lanes.
- `R`: generated feasible route columns, each tied to one vehicle, period and subset of physical asset-lane moves.

Demand is indexed by `(equipment_category, zone_id, period)`. Every category × zone × period combination must be present, including explicit zero-demand rows. Multi-category demand rows must name their category.

Opening inventory is reconciled by category × zone against the unique physical asset registry. The legacy single-category `initial_inventory_by_zone` remains accepted; for multi-category inputs, `initial_inventory_by_category_zone` is mandatory and its totals must reconcile to the aggregate inventory if that aggregate is supplied.

## Shared fleet and compatibility

Each vehicle has its own:

- `capacity_units`;
- shift start and end;
- activation, distance and driver-hour costs;
- optional maximum payload weight and volume;
- optional `supported_equipment_categories` list.

An omitted `supported_equipment_categories` means the input declares no category restriction; the vehicle is treated as compatible with every category in the scenario. This is a permissive modelling default, not a factual statement about the real vehicle. The analyst should populate the list where equipment compatibility is known.

When any vehicle declares a maximum payload weight (or volume), every vehicle in the modeled fleet must declare that dimension and every transferable physical asset must provide its corresponding measurement. This prevents one vehicle with a missing value from silently acting as an unlimited-capacity vehicle.

`vehicle_load_units` is a normalized common planning unit across categories. It must be calibrated with a shared operational rule (for example, loading-slot equivalents); it is not automatically equal to “one item” across unlike equipment. Weight (`vehicle_load_weight_kg`) and volume (`vehicle_load_volume_m3`) provide additional physical caps. The exact route DP checks the cumulative load after each stop for load units, kg and m³, and the vehicle must return to the depot with zero load.

This is not a three-dimensional packing model. It does not decide orientation, stacking, physical geometry, fragility, tie-downs, temperature-control requirements, contamination separation, or medical/handling compatibility beyond the declared category compatibility list and capacities. Those requirements must be translated into conservative eligibility/capacity inputs by the analyst, or handled in a later extension.

## Optimization formulation

Let:

- `x[a,z,t]` indicate asset `a` is present at zone `z` at period opening `t`;
- `y[a,z,t]` indicate asset `a` starts a rental in zone `z` and period `t`;
- `u[c,z,t]` be unmet demand for category `c` at zone `z` in period `t`;
- `p[a]` indicate purchase candidate `a` is selected;
- `r[k]` indicate feasible route column `k` is selected.

The objective continues to reconcile as:

\[
\min \; C_{purchase}+C_{vehicle}+C_{nonvehicle\ transfer}
+ C_{unmet}-C_{platform\ service\ contribution}.
\]

The category-specific demand balance is:

\[
\sum_{a\in A_c} y_{a,z,t}+u_{c,z,t}=D_{c,z,t},
\]

where `A_c` contains only assets whose immutable `equipment_category` is `c`.

Shared vehicle usage is enforced in the master MILP:

\[
\sum_{k\in R(v,t)} r_k \le 1 \qquad \forall v,t.
\]

Thus a vehicle route selected for one or more categories consumes the same one-route-per-vehicle-period allowance; the model does not create a separate copy of the vehicle for every category. A route column is generated only if its vehicle supports all categories in that column. Its exact small-instance VRPTW subproblem enforces load-unit, weight and volume capacity along the full stop sequence.

Physical asset movement, zone flow, owner transfer limits, lane-period limits, purchase budget, rental occupancy and category-specific demand constraints remain in the common MILP. Owner and lane limits are shared across categories when they refer to the same owner or lane.

## Timing conventions retained

- Planning periods are fixed 24-hour days; horizon is at most seven periods.
- A transfer selected in period `t` enters destination inventory at opening of `t+1`.
- Period-`t` demand is served only by assets present at opening of `t`.
- Each physical asset has one immutable category and cannot be substituted across categories.
- A rental consumes the physical asset for the declared deterministic whole-period duration.
- Each vehicle can be selected for at most one route column per period. A route column can contain multiple pickup/delivery pairs up to `max_moves_per_route`, but the generated route universe is bounded.

## Reproducible synthetic example

Run:

```bash
python -m examples.operations.build_toy_multi_category_integrated
python -m examples.operations.run_toy_multi_category_integrated
```

The fixture contains two categories (`oxygen_concentrator`, `wheelchair`), two unique physical assets and one shared mixed-capability vehicle. The generated route has a peak load of 2 normalized units, 13 kg and 0.800 m³, below the synthetic vehicle limits of 2 units, 20 kg and 1.000 m³. Both category-specific units of demand are served in the synthetic scenario.

The output is a software fixture. Its objective value and all input costs are synthetic, and must not be interpreted as observed performance or a buying recommendation. See `outputs/0.16/multi_category_shared_fleet/`.

## Input preparation

The strict CSV assembler consumes seven inputs in `data/templates/integrated_operations/`:

- `integrated_assets.csv`;
- `zones.csv`;
- `lanes.csv`;
- `period_demand.csv`;
- `vehicle_fleet.csv`;
- `directed_travel_matrix.csv` (may be empty only when Euclidean fallback is intentionally used);
- `owner_transfer_capacity.csv` (may be empty if no additional owner-period cap is imposed).

`scenario_metadata.json` declares categories and, for multi-category runs, category-by-zone opening inventory. The fleet categories column is JSON text. Headers are exact and versioned; use the templates rather than editing column names manually.

The model's normalized demand table is a prepared planning input, not the raw event log. The operations team should continue collecting the canonical demand, rental, physical-asset, supplier-offer, actual-transfer and vehicle-cost records. The analyst assembles and documents this planning scenario from those source tables.

## Important limitations

- Short deterministic horizon only: 1–7 fixed 24-hour periods.
- One common depot and static directed travel times.
- At most one route column per vehicle per period.
- Up to `max_moves_per_route` asset movements per route; existing exact route tasks are capped at 18 stops/tasks under the small-instance VRPTW implementation, and the route-column universe is bounded by `max_movement_options_per_period`.
- The route generator is exact only for each generated vehicle-specific movement subset under the stated static route assumptions. The integrated MILP is globally optimal only over the complete generated route-column universe and declared deterministic model.
- No time-dependent congestion, driver breaks, stochastic travel, vehicle reload at depot, 3D loading/packing, vehicle maintenance calendar, or live vehicle dispatch.
- No stochastic rental-duration decision within this integrated MILP; duration remains a deterministic whole-period input.
- The model does not automatically derive probability distributions from 0.4–0.6 estimators, nor does it automatically transfer coefficients or forecasts into this model.
- `platform_net_contribution_per_rental_toman` must be reconciled and defined consistently for each asset/channel. It is not GMV and is not statutory accounting profit.
- `capacity_units` must be comparable across categories. Unknown weight, volume, dimensions, legal/clinical handling requirements or compatibility must not be guessed.

Solver optimality and passing tests establish implementation behavior for the declared model. They do not establish forecast validity, data quality, real fleet availability, actual road feasibility, clinical suitability, or business profitability.
