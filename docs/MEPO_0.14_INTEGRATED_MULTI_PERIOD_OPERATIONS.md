# MEPO 0.14.0 — Integrated Multi-Period Asset, Service, Purchase and Routing Optimization

## 1. Purpose and decision question

MEPO 0.14 replaces the sequential 0.12–0.13 workflow with one bounded MILP that jointly chooses:

1. which discrete owned-asset purchase candidates to acquire;
2. which physical asset serves each zone-period demand unit;
3. which physical assets move on which directed lane and period;
4. which feasible single-vehicle route columns carry those movements;
5. how much demand remains unmet.

The decision question is:

> Given a fixed one-category, multi-zone, short planning horizon, a registered set of existing physical assets, discrete purchase candidates, transfer lanes, a homogeneous fleet, period demand and route-time data, what combination of purchases, rental starts and vehicle routes minimizes purchase cost, logistics cost and unmet-demand penalty?

MEPO remains an analytical research kernel. This is not a live reservation, dispatch, purchase-order or payment system.

## 2. Scope and hard boundaries

The current release is deliberately bounded:

- one equipment category per solve;
- one to seven 24-hour planning periods;
- one common depot;
- homogeneous vehicles only;
- static, deterministic directed travel times and distances;
- at most eight authorized asset × lane movement options in the scenario;
- at most three physical moves in one route column by default (configurable up to three);
- route columns use the existing exact small-instance VRPTW solver and its 18-task limit;
- deterministic rental duration in whole planning periods;
- one route column is one vehicle's daily route; at most one route per vehicle per period;
- at most one new rental start per physical asset in a period;
- period-t demand is served only by assets present at the opening of period t;
- a transfer chosen in period t enters destination inventory at the opening of period t+1;
- purchase is a binary choice among explicitly listed candidates; no continuous purchase quantity or endogenous supplier lead-time estimation is included.

A transfer that arrives during period t is intentionally not used to serve period-t demand. This is a conservative period-boundary convention, not a claim that same-day service is physically impossible.

## 3. Sets and indices

- \(A\): physical assets and discrete purchase candidates;
- \(Z\): service zones;
- \(T=\{1,\ldots,H\}\): planning periods;
- \(T^+=\{1,\ldots,H+1\}\): opening inventory states;
- \(L\): directed transfer lanes;
- \(R_t\): feasible single-vehicle route columns generated for period \(t\);
- \(D_{zt}\): integer demand in zone \(z\), period \(t\).

An asset has one stable physical `asset_id`. Listing IDs are not physical-asset IDs. Existing physical assets must reconcile exactly to the declared opening inventory by zone. Purchase candidates are not counted in opening inventory.

## 4. Decision variables

All variables are binary or integer:

- \(x_{azt}\): 1 if asset \(a\) is present in zone \(z\) at the opening of state period \(t\);
- \(y_{azt}\): 1 if asset \(a\) starts a rental serving one unit of demand in zone \(z\), period \(t\);
- \(u_{zt}\): unmet demand units in zone \(z\), period \(t\);
- \(p_a\): 1 if discrete owned purchase candidate \(a\) is acquired;
- \(r_k\): 1 if generated vehicle route column \(k\) is selected.

The route-column universe is built before solving the master MILP. A route column identifies one feasible subset of physical asset movements, the route stop sequence, service start times, and vehicle route cost.

## 5. Objective

\[
\min \quad
\sum_{a\in A^{buy}} c_a^{buy}p_a
+\sum_{k\in R} c_k^{vehicle}r_k
+\sum_{k\in R}\left(\sum_{(a,l)\in k}c_l^{nonvehicle}\right)r_k
+\sum_{z\in Z}\sum_{t\in T}\pi_{zt}u_{zt}
-\sum_{a\in A}\sum_{z\in Z}\sum_{t\in T}\gamma_a y_{azt}.
\]

Where:

- \(c_a^{buy}\): discrete purchase cost;
- \(c_k^{vehicle}\): fixed vehicle activation, road travel and driver-time cost from the existing route solver;
- \(c_l^{nonvehicle}\): per-asset lane cost that must exclude vehicle/driver transport cost;
- \(\pi_{zt}\): analyst-specified incremental penalty for one unmet unit, beyond the foregone service contribution; avoid counting the same lost contribution twice.
- \(\gamma_a\): platform net contribution per fulfilled rental for asset \(a\), supplied explicitly for each existing asset and purchase candidate.

The model reports platform service net contribution, vehicle-route cost, non-vehicle lane cost, purchase cost and unmet penalty separately. `objective_cost_toman` is a net objective value and may be negative when service contribution exceeds modeled costs. Do not treat it as statutory profit, NPV or a fully reconciled P&L. For owned assets, the per-rental contribution should be rental receipts less directly attributable variable operating costs, excluding purchase capex and the route/lane costs already modeled separately. For third-party assets, it should represent platform-retained commission/revenue less direct platform-borne variable costs under the actual settlement/contract policy; do not count GMV or pass-through owner payouts as platform revenue. Finance policy must be documented. If this contribution is unknown, do not silently enter zero; collect/derive it or mark the scenario as provisional outside a decision run.

## 6. Core constraints

### 6.1 Asset location and purchase activation

Every existing asset occupies exactly one zone in every opening state. A purchase candidate occupies no zone before its availability period; if purchased, it appears in its declared home zone from that period onward.

### 6.2 Asset flow

For each asset, zone and period:

\[
x_{a,z,t+1}-x_{a,z,t}
+\sum_{k\in Out(a,z,t)}r_k
-\sum_{k\in In(a,z,t)}r_k
-\mathbf{1}_{a\text{ activates here}}p_a=0.
\]

A selected outbound movement is also bounded by the asset's opening location. The same asset cannot be selected in more than one route column in the same period. A failed or unselected route does not change the asset's zone.

### 6.3 Route, lane, owner and fleet capacity

- one selected route column consumes one vehicle for that period;
- selected route columns per period cannot exceed fleet size;
- each asset can move at most once in one period;
- lane-period movement counts cannot exceed `max_units_per_period`;
- third-party movements are subject to `owner_transfer_capacity_per_period` when a cap is supplied; an omitted owner cap means no additional owner-wide ceiling is imposed by this model;
- every route column is a feasible paired pickup/delivery route for one vehicle, respecting signed vehicle load, shift window, pickup/delivery precedence and lane minimum travel time.

A route-column subset may contain more than one physical asset, but the same asset cannot appear twice in that column.

### 6.4 Rental availability and occupation

A rental start requires the asset to be present in the service zone at the opening of the period. Existing rentals that cross the horizon boundary are represented by `initial_occupied_until_period`; the asset remains in physical inventory but is not available before that first-free period. If an asset becomes available part-way through a 24-hour period, the model conservatively waits until the next period opening before starting a rental.

An asset starting a rental is occupied for `rental_duration_periods` whole periods. Occupation is combined with selected movement columns so an asset cannot move during an active rental or start a rental in a period in which it is being moved.

### 6.5 Demand balance

\[
\sum_{a\in A}y_{azt}+u_{zt}=D_{zt},\qquad z\in Z,t\in T.
\]

Each physical asset can serve at most one new rental start in a period. This is a capacity-planning approximation, not individual customer/Listing choice. It does not silently reassign a named customer's selected Listing; the integrated demand input is aggregated service demand.

### 6.6 Capital budget

\[
\sum_{a\in A^{buy}}c_a^{buy}p_a\le B.
\]

## 7. Route-column generation and optimality scope

For each period, MEPO enumerates all movement subsets up to `max_moves_per_route`, then invokes the existing exact small-instance single-vehicle VRPTW solver for each subset. Only route subsets returned with status `optimal` or `infeasible` are accepted. A time-limited, non-optimal or otherwise uncertified subset aborts candidate generation; the model does not silently solve over an incomplete route universe.

The scenario is limited to eight authorized asset × lane movement options; the route subset size is at most three. This bounds the column universe. The integrated master MILP is globally optimal only over the complete generated candidate columns and the declared period-level assumptions.

`time_limit_seconds` is a shared wall-clock budget for route-column generation and the integrated master MILP. If the full candidate universe cannot be generated within that budget, the solver raises `TimeoutError` rather than claiming an optimum over incomplete columns.

If the solver returns a non-zero MIP gap, the run metadata states that the solver terminated within the requested relative gap and does not claim an exact mathematical optimum. A zero gap and `optimal` status support a global-optimum claim only within the declared candidate universe and the exact route-column subproblems.

## 8. Input CSV assembler

Analyst templates are under `data/templates/integrated_operations/`:

- `integrated_assets_template.csv` — one row per physical asset or discrete purchase candidate, including net platform contribution per fulfilled rental and its initial busy period when applicable;
- `zones_template.csv` — zone IDs and coordinates;
- `lanes_template.csv` — directed equipment-transfer lane parameters;
- `period_demand_template.csv` — explicit demand for every zone × period;
- `vehicle_fleet_template.csv` — homogeneous fleet economics and shifts;
- `directed_travel_matrix_template.csv` — complete directed depot/zone road matrix when used;
- `owner_transfer_capacity_template.csv` — optional owner-wide movement caps;
- `scenario_metadata_template.json` — category, horizon, budget, depot, solver bounds and provenance.

`assemble_integrated_operations.py` requires exact CSV headers, rejects duplicate directed arcs and duplicate owner capacity rows, strictly parses Boolean fields, validates the completed Pydantic contract and records SHA-256 fingerprints of the metadata and every input CSV. Opening inventory is derived from existing physical asset rows only. The optional initial-occupation boundary is an analyst-derived period from the known active rental/return schedule; it is not an estimate invented by the optimizer. Every asset row must include `platform_net_contribution_per_rental_toman`, including an explicit evidence-backed value or a declared scenario assumption.

Example:

```bash
python -m examples.operations.assemble_integrated_operations \
  --input-dir /path/to/analyst-csvs \
  --metadata /path/to/scenario_metadata.json \
  --output-json /path/to/integrated_scenario.json

python -m examples.operations.run_integrated_operations \
  --input /path/to/integrated_scenario.json \
  --output-dir /path/to/results
```

## 9. Reproduce the synthetic demonstration

```bash
python -m examples.operations.build_toy_integrated_operations
python -m examples.operations.run_integrated_operations \
  --input data/synthetic/integrated/integrated_operations_scenario_0_14.json \
  --output-dir outputs/0.14/integrated_operations
PYTHONPATH=. python scripts/export_integrated_operations_schemas.py
```

The included two-zone example compares a discrete owned purchase candidate against moving an existing owned physical asset. With its synthetic inputs, the model selects the existing asset transfer, moves one unit in period 1 and serves one unit of demand from the destination in period 2. The result is a software fixture, not a buying or transfer recommendation.

## 10. Outputs

- `integrated_operations_plan.json` — complete plan, objective decomposition, outcomes, asset states and run metadata;
- `simulation_schedule.json` — schedule rows compatible with `ScheduledAssetTransfer`;
- `purchase_decisions.csv`;
- `asset_moves.csv`;
- `demand_outcomes.csv`;
- `asset_balances.csv`;
- `integrated_operations_report.md`.

## 11. Limitations and deferred work

- one equipment category per run; there is no cross-category competition for vehicles;
- no heterogeneous fleet, multiple depots, breaks, time-dependent congestion, reloads or multiple daily trips;
- no continuous purchase quantities, procurement lead-time distributions, financing, depreciation or asset lifecycle cash flows;
- no stochastic demand, random/Kaplan–Meier rental duration or uncertain transfer failure inside this MILP; initial active rentals are represented only by a deterministic first-free period;
- per-rental platform contribution is supplied as a scenario input, not inferred or fully reconciled by this model; statutory accounting, tax, working capital and lifecycle depreciation are outside this objective;
- no within-period inventory service from assets transferred that day;
- no individual-customer Listing-choice decision; aggregated demand is a capacity-planning input;
- no customer booking, payment, purchase-order execution or live dispatch;
- candidate route size and asset-lane options are explicitly capped; a candidate universe outside these limits is rejected;
- route-column generation can be computationally expensive; the shared time limit applies to full column generation plus the master solve;
- vehicle route cost and non-vehicle lane cost may overlap economically and remain separate.

The next substantive research steps are multi-category shared fleet capacity, heterogeneous fleet/resource constraints, longer horizons with rolling-horizon re-optimization, procurement lead times, stochastic duration/demand and joint simulation-based policy evaluation.


### Strict pickup-availability boundary

`available_from_min` is the earliest permitted pickup-service start. `available_until_min`, when supplied, is an exclusive upper bound on **pickup-service completion**. The pickup service must finish strictly before this value; equality is infeasible. A small numerical tolerance is subtracted when the route solver's inclusive latest-service-start convention is translated into this exclusive completion bound.
