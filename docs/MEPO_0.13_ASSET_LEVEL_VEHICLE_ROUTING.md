# MEPO 0.13.0 — Asset-Level Transfer Planning and Vehicle Routing

## Purpose and boundary

MEPO 0.12 solves an aggregate, time-expanded inventory-rebalancing model. It determines integer unit movements by directed lane and planning period, but it does not identify which physical device moves or assign those moves to vehicles.

MEPO 0.13 adds a sequential adapter that:

1. reconciles the aggregate plan against one-row-per-physical-asset inventory;
2. selects eligible `asset_id` records without reusing a device;
3. applies explicit owner transfer authorization and pickup-availability windows;
4. creates paired pickup/delivery route tasks;
5. routes each daily batch with the existing homogeneous-fleet VRPTW solver;
6. exports the resulting service-complete schedule using the event-simulation contract.

The adapter does **not** re-optimize the quantity or timing in the aggregate plan. Aggregate transfer decisions are fixed inputs. This is a sequential planning architecture, not one integrated inventory-routing MILP and not a production dispatch system.

## Business invariants

- One `asset_id` means one physical device, even when it appears in more than one Listing.
- The physical asset registry must reconcile exactly to the aggregate plan's initial inventory by zone.
- An owned asset requires internal transfer authorization. A third-party asset requires an owner ID and explicit transfer authorization.
- A third-party asset that is not authorized is not a candidate; no substitute device or Listing is chosen silently.
- An asset can be assigned at most once in one daily batch and changes zone only after its full route batch succeeds.
- A failed route does not change the device's current zone and does not make it eligible at the destination.
- Each paired pickup and delivery is assigned to the same vehicle.
- The minimum calibrated lane duration is enforced from pickup-service completion to delivery-service start.
- The asset is locked against new rentals from pickup-service start, departs after loading service, and becomes available in the destination only after unloading service is complete.
- Customer-selected Listing, ownership channel and owner asking price are not changed by routing.
- Vehicle route cost and aggregate lane transfer cost are reported separately because their economic definitions may overlap.

## Input contracts

The canonical model is `AssetTransferRoutingScenario` in `mepo/operations/transfer_routing.py`.

### Aggregate rebalancing plan

The plan must have status `optimal` or `feasible_limit` and contain directed decisions with a lane ID, origin, destination, departure period, integer unit count and aggregate lane cost. Each lane ID and endpoint pair must match the vehicle-routing lane input. The aggregate plan remains the source of how many units are moved; this release only assigns physical units and routes them.

### Physical assets

`physical_assets_template.csv` has exactly one row per physical device:

- `asset_id`: stable and unique physical ID, not a Listing ID;
- `equipment_category`: the single category solved in this run;
- `current_zone_id`: starting service zone;
- `channel`: `owned_listing` or `third_party_listing`;
- `owner_id`: blank for owned assets, required for third-party assets;
- `transfer_authorized`: explicit true/false movement permission;
- `vehicle_load_units`: normalized vehicle-capacity consumption;
- `available_from_min`: earliest pickup-service start, minutes from the planning horizon start;
- `available_until_min`: exclusive latest availability bound; pickup service must finish before this time.

Asset IDs may be present in several Listings, but the physical asset file must contain only one row for that device. The number of asset records in each zone must exactly match `initial_inventory_by_zone`.

### Zones, lanes and fleet

`zone_coordinates_template.csv` stores anonymized zone-centroid coordinates in local kilometres. `transfer_lanes_template.csv` stores directed lane definitions and the minimum lane travel duration. Reverse movement requires a separate lane row and ID. `vehicle_fleet_template.csv` stores vehicles; the current exact routing solver requires a homogeneous fleet with unique vehicle IDs.

If `directed_travel_matrix_template.csv` is supplied, it must contain every directed arc among the depot and all zones, including asymmetric distance and travel-time values. It is static and deterministic. If it is omitted, the route solver uses Euclidean distance and the configured average speed; this is only a geometric approximation, not a road-network ETA.

`scenario_metadata_template.json` supplies the scenario ID, planning date, equipment category, initial inventory, depot, speed, release buffer, time limit and provenance note. An optional aggregate-plan JSON is also required by the assembler.

## Mathematical/algorithmic formulation

The aggregate plan defines `m_{l,t}` physical unit moves on directed lane `l` departing in period `t`. For each such unit, the adapter chooses one eligible physical asset `a` at the lane origin, then creates two paired tasks:

- pickup task at the origin with positive load delta `q_a`;
- delivery task at the destination with negative load delta `-q_a`.

For every pair, delivery service start must satisfy:

\[
T^{delivery,start} \ge T^{pickup,start} + s^{pickup} + \tau_l,
\]

where `s^{pickup}` is pickup service duration and `τ_l` is the minimum calibrated lane duration. The route generator enforces vehicle capacity after each task, pickup-before-delivery precedence, time windows, vehicle shift, return to depot and same-vehicle pairing.

The asset lock time is the pickup-service start. Vehicle departure is pickup-service completion. Planned arrival is delivery-service completion. These are intentionally distinct timestamps:

\[
T^{lock}=T^{pickup,start},\quad
T^{departure}=T^{pickup,start}+s^{pickup},\quad
T^{available,destination}=T^{delivery,start}+s^{delivery}.
\]

The output `simulation_schedule` maps these times to `ScheduledAssetTransfer`. The event simulator reserves the asset at `asset_lock_time_hours`, marks it in transit at `departure_time_hours`, and releases it in the destination at `planned_arrival_time_hours`.

## Daily routing and limits

The existing DP/route-column VRPTW solver is exact only within its documented small-instance scope. Each departure period is processed as one daily routing batch. At most 18 tasks (nine physical transfers) are accepted per batch. A larger batch is explicitly reported as unsupported/unrouted; the adapter does not split it into smaller routes or claim a global optimum for an altered schedule.

The fleet must be homogeneous. The current model permits multiple vehicles, but each vehicle can perform only one route in the daily batch. It does not model multiple trips, reloads, driver breaks, heterogeneous vehicles, shift-dependent traffic, stochastic travel or time-dependent congestion.

## Costs and interpretation

The plan reports:

- `aggregate_lane_transfer_cost_toman`: the lane-level unit cost already present in the 0.12 plan, for fully routed decisions only;
- `vehicle_route_cost_toman`: route objective costs from the vehicle solver.

These values are not automatically summed. Lane cost may already include a contracted transport charge, and vehicle route cost may overlap with it. Cost payer/accounting policy must be reconciled separately before using either figure in a financial decision.

`optimal` means all fixed aggregate moves were mapped to physical assets and routed with optimal route-column selection within the existing exact solver scope. It does not certify that the aggregate 0.12 decisions are economically optimal after vehicle costs, nor that physical movement is operationally authorized unless the source authorization is accurate.

## Run the synthetic example

```bash
python -m examples.operations.build_toy_asset_transfer_routing
python -m examples.operations.run_asset_transfer_routing \
  --input data/synthetic/transfers/asset_transfer_routing_scenario_0_13.json \
  --output-dir outputs/0.13/asset_transfer_routing
```

The demo contains two physical assets, two ownership channels, a two-zone directed static road-time matrix, and one homogeneous vehicle. It is a software fixture, not evidence about real routes, costs, fleet performance or transfer permissions.

## Assemble an analyst scenario

```bash
python -m examples.operations.assemble_asset_transfer_routing \
  --metadata /path/to/scenario_metadata.json \
  --plan /path/to/geographic_rebalancing_plan.json \
  --assets /path/to/physical_assets.csv \
  --zones /path/to/zone_coordinates.csv \
  --lanes /path/to/transfer_lanes.csv \
  --vehicles /path/to/vehicle_fleet.csv \
  --road-matrix /path/to/directed_travel_matrix.csv \
  --output /path/to/asset_transfer_routing_scenario.json
```

`--road-matrix` is optional. Validate and run the assembled scenario:

```bash
python -m examples.operations.run_asset_transfer_routing \
  --input /path/to/asset_transfer_routing_scenario.json \
  --output-dir /path/to/transfer-routing-results
```

## Event-simulator connection

The `simulation_schedule.json` output contains exact `ScheduledAssetTransfer` fields. `asset_lock_time_hours` is the pickup-service start, `departure_time_hours` is pickup-service completion/vehicle departure, and `planned_arrival_time_hours` is delivery-service completion. During pickup/loading, the event simulator reserves the asset so it cannot be assigned to a new rental. At departure, it becomes in transit. It becomes usable in the destination zone only after planned arrival.

For older scenario files without `asset_lock_time_hours`, the event simulator preserves legacy behaviour and locks the asset at departure time. New routed schedules should always include the lock timestamp.

## Acceptance and regression tests

The test suite checks inventory reconciliation, unique asset IDs, owner authorization, availability windows, vehicle capacity, unique vehicle IDs, directed-matrix completeness, lane minimum time, pickup/delivery same-vehicle pairing, batch-size limits, period-to-period asset zone updates, exact simulation projection, pickup-time reservation, and CSV ingestion.

See `docs/MEPO_0.13_ACCEPTANCE_CRITERIA.md` and `docs/MEPO_0.13_TEST_RESULTS.md` for release evidence and limits.
