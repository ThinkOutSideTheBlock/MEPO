# MEPO 0.12.0 — Geographic Asset Rebalancing

## Purpose

MEPO 0.12 adds two related but deliberately separate capabilities:

1. A **time-expanded multi-zone MILP** that recommends aggregate integer asset movements across planning periods for one equipment category.
2. **Pre-scheduled physical transfers in the event simulator**, where a specific physical asset becomes unavailable while in transit and can only serve a Listing in its destination zone after arrival.

This is not a vehicle-routing model, live dispatch system, warehouse-management system, or production transfer workflow.

## Business invariants

- A physical asset is one indivisible unit, regardless of how many zone-specific Listings expose it.
- An asset can be located in only one service zone at a time, or in transit.
- An asset in transit cannot fulfil a rental in either its origin or destination zone.
- An asset becomes eligible in the destination zone only after its scheduled arrival event.
- A transfer does not change the customer's selected Listing and never silently substitutes another Listing.
- Owner-wide shared capacity from 0.10 remains in force for third-party assets.
- A per-Listing availability report is not necessarily additive when multiple Listings refer to the same physical asset. Systemwide utilization is computed on unique physical asset IDs.
- Each aggregate rebalancing scenario represents exactly one equipment category. Different categories require separate solves unless a future multi-commodity formulation is introduced.
- Historical transfer observations and planned transfer decisions are different records. Actual history belongs in `AssetTransferEventRecord`; modelled lane costs and schedules are analyst-prepared inputs.

## 1. Aggregate multi-zone MILP

### Sets and indices

- `z ∈ Z`: anonymized service zones.
- `t ∈ {1,...,T}`: planning periods.
- `l ∈ L`: directed transfer lanes, each with origin `o(l)` and destination `d(l)`.
- `τ_l = ceil(travel_time_hours_l / period_hours)`: conservative integer travel lead time, at least one period.

### Parameters

- `I0_z`: opening integer inventory in zone `z`.
- `D_zt`: demand in zone `z`, period `t`.
- `p_zt`: unmet-demand penalty per unit.
- `c_l`: transfer cost per unit on lane `l`.
- `U_l`: maximum units that can depart on lane `l` in a period.
- `h`: holding cost per unit per period.

Every zone-period must be explicitly present in the input, including a confirmed zero-demand cell. Missing data must not be interpreted as zero demand.

### Decision variables

- `x_lt ∈ Z_+`: units departing on lane `l` at the end of period `t`.
- `u_zt ∈ Z_+`: unserved demand in zone `z`, period `t`.
- `I_zt ∈ Z_+`: inventory remaining in zone `z` at the end of period `t`.

### Objective

\[
\min \sum_{l,t} c_l x_{lt} + \sum_{z,t} p_{zt}u_{zt} + h\sum_{z,t}I_{zt}
\]

### Inventory flow

Let inbound transfers be units on lanes arriving at the beginning of period `t`, i.e. those departing in `t - τ_l`. Then:

\[
I_{zt}=I_{z,t-1}+\sum_{l:d(l)=z,\;t-\tau_l\ge1}x_{l,t-\tau_l}
-(D_{zt}-u_{zt})-\sum_{l:o(l)=z}x_{lt}
\]

with `I_z0 = I0_z`.

All transfer lanes have a minimum one-period travel time. A transfer departing in period `t` cannot serve demand in period `t`; it can serve demand at the start of its arrival period. Travel time is rounded up to whole periods, so the approximation is conservative relative to the supplied planning-period length.

### Other constraints

\[
0\le x_{lt}\le U_l,\qquad 0\le u_{zt}\le D_{zt},\qquad I_{zt}\ge0
\]

All units are integer. The model conserves aggregate inventory, accounts for units in transit, and cannot create inventory. Transfers arriving after the planning horizon are reported as in-transit units and are not counted as end-of-horizon stock.

The reported MILP optimality claim applies only to this declared aggregate flow model and supplied data. It does not establish optimal vehicle routes, driver schedules, stochastic transfer reliability, or physical asset-ID assignments.

## 2. Event-simulation transfer contracts

The event simulator uses three explicit records:

- `TransferLane`: directed origin/destination, travel duration, cost per asset, daily capacity and cost bearer.
- `AssetInitialLocation`: one initial zone per physical asset when the asset is exposed through listings in multiple zones.
- `ScheduledAssetTransfer`: a planned movement of one specific physical asset, with a lane and departure time in hours from simulation start.

At departure, the event engine verifies that the asset is in the lane origin and is not rented or otherwise occupied. A successful departure removes the asset from geographic availability until the arrival event. A failed departure remains a failed planned move; it does not teleport the asset. A later transfer must still pass its own origin/availability checks.

The lane's `max_units_per_day` is checked against the number of scheduled asset transfer records in that simulation day. It is not a vehicle route or payload optimization.

Transfer cost is charged at departure. Platform-borne cost reduces platform contribution. An `owner` cost bearer is accepted only for an asset mapped to a third-party owner. Costs are not automatically reconciled to the finance ledger; an observed transfer's actual cost should be recorded with a cost reference in the historical transfer-event dataset.

## 3. Historical transfer data

`asset_transfer_events_template.csv` has one row per actual or explicitly planned/failed/cancelled movement record as represented by the source system. It captures:

- stable transfer event and physical asset IDs, plus optional equipment category for lane grouping;
- origin and destination anonymized zone IDs;
- transfer status;
- planned and actual departure/arrival timestamps;
- distance, actual cost and cost-record reference;
- optional vehicle and logistics-provider pseudonymous IDs.

Completed historical transfers require actual departure and arrival timestamps, with arrival strictly later than departure. If actual cost is supplied, a cost-record reference is required. Do not invent missing distance, time, cost or provider fields. Keep direct customer addresses and personal identifiers outside the research dataset.


## 3.1 Descriptive transfer-lane calibration

`AssetTransferEventRecord` now includes an optional `equipment_category`. The CLI `examples.estimation.calibrate_transfer_lanes` groups records by equipment category × directed origin-destination pair and reports:

- counts of planned, completed, failed and cancelled movements;
- mean, median and P90 travel time from completed rows with actual departure/arrival timestamps;
- median and P90 distance from non-missing recorded distances;
- median and P90 actual cost from non-missing cost values, including recorded costs of failed movements;
- sample sizes for all descriptive metrics and warnings for zero/fewer-than-five observations.

Unknown equipment categories are kept in a separate `unknown` group. The JSON report records row count, source SHA-256, provenance and run assumptions. The result is a descriptive evidence table, not a lane generator: it does not identify a cost payer, predict future congestion, estimate a travel-time distribution, or establish that a historical route is currently available. Review samples and cost-accounting semantics before manually preparing `TransferLane` or `RebalancingLane` inputs.

Run:

```bash
python -m examples.estimation.calibrate_transfer_lanes \
  --input /path/to/asset_transfer_events.csv \
  --output-dir /path/to/lane-calibration \
  --provenance observed \
  --provenance-note "Source period, extraction rule and timezone documented"
```

## 4. Input templates and execution

### Event-simulator schedule inputs

- `data/templates/simulation/transfer_lanes_template.csv`
- `data/templates/simulation/asset_initial_locations_template.csv`
- `data/templates/simulation/scheduled_asset_transfers_template.csv`

Assemble them with the existing scenario and CLI:

```bash
python -m examples.simulation.assemble_simulation_config \
  --base-config /path/to/event_simulation_base.json \
  --output /path/to/event_simulation_with_transfers.json \
  --transfer-lanes /path/to/transfer_lanes.csv \
  --asset-initial-locations /path/to/asset_initial_locations.csv \
  --scheduled-transfers /path/to/scheduled_asset_transfers.csv
```

Run the event simulator as before:

```bash
python -m examples.simulation.run_simulation \
  --input /path/to/event_simulation_with_transfers.json \
  --output-dir /path/to/outputs \
  --replications 100
```

Event-log capture remains restricted to exactly one replication to control output size.

### Aggregate optimizer

Prepare one JSON scenario from `data/templates/rebalancing/geographic_rebalancing_scenario_template.json`, including an explicit equipment category and all zone-period demand rows. Then run:

```bash
python -m examples.operations.run_geographic_rebalancing \
  --input /path/to/geographic_rebalancing_scenario.json \
  --output-dir /path/to/rebalancing_outputs
```

The output directory contains the plan JSON, transfer-decision CSV, demand-outcome CSV, inventory-balance CSV and Markdown report.

## 5. Synthetic example

The repository includes:

- `examples/operations/build_toy_geographic_rebalancing.py`: a three-zone, seven-period aggregate example.
- `examples/simulation/build_geographic_transfer_demo.py`: a two-zone scenario in which one owned physical asset appears through two zone-specific Listings and is moved using a pre-scheduled lane.

Both are synthetic software demonstrations. Their transfer costs, travel times, demand penalties, inventory and arrival processes are not market observations or policy recommendations.

## 6. Limitations and next work

- The aggregate MILP is single-category per solve and uses interchangeable units; it does not map decisions to physical asset IDs.
- The event simulator accepts pre-scheduled transfers, not optimized schedules from the MILP. A reconciliation/adapter is still needed to turn aggregate decisions into asset-specific feasible schedules.
- Neither component routes vehicles, combines multiple assets into vehicle tours, models driver hours, road-network congestion, loading time, transfer failures, time-varying lane capacity or transfer uncertainty.
- The event simulator currently does not make zones dynamically available to third-party owner assets beyond their declared physical locations and planned transfers.
- Cross-zone demand and inventory rebalancing should be calibrated from historical demand, listing availability and actual transfer-event records before real decisions are considered.
- An actual transfer's opportunity cost, cost bearer, owner consent and responsibility rules remain business-policy inputs.

MEPO remains a research and decision-engineering framework, not a production marketplace or live dispatch application.
