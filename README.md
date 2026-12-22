# MEPO — Medical Equipment Marketplace Optimization Framework

**Project type:** modular analytical research kernel / decision laboratory.
**Current development baseline:** 0.24.0 (`main`, recovered release line).
**Not:** a marketplace product, booking backend, payment system, supplier portal, or live dispatch application.

## In one sentence

MEPO helps a medical-equipment rental business decide **what equipment to own, how much independent-owner capacity to source, where and when to deploy capacity, and which financial/operating policies create the strongest sustainable economic value**—using reproducible economic, financial, game-theoretic, simulation, and operations-research models.

## The business model represented

- Independent equipment owners set their own rental asking prices; the platform earns a percentage commission.
- The platform owns some equipment and sets rental prices for those assets.
- Customers select specific listings. Models must not silently move demand between owned and independent listings unless customer choice is explicitly modelled.
- The platform controls logistics analytically; vehicles may be owned or contracted.

## What the current model solves

Version 0.3.1 contains a deterministic, multi-segment asset portfolio model. Version 0.4.0 adds canonical empirical-data contracts, strict CSV ingestion, descriptive monthly demand estimation and Kaplan-Meier rental-duration estimation. Version 0.5.0 adds a pooled multinomial-logit listing-choice estimator with an explicit no-purchase alternative, using only listings actually shown to customers and only decision sets with a resolved selected/no-purchase outcome. Version 0.6.0 adds a descriptive supplier offer-response and fulfillment reliability estimator for actual offers sent to independent owners. Version 0.7.0 adds a two-stage scenario-based sourcing MILP: owned purchases are shared across uncertainty states while fulfilment is optimized within each realized joint demand/supply state, with a CVaR shortfall penalty. Version 0.8.0 adds interval distributional robustness over scenario probabilities, a conservative robust system-service chance constraint, and like-for-like deterministic-reference / nominal-stochastic / robust policy comparison. Version 0.9.0 adds a reproducible discrete-event simulator for Poisson arrivals, fixed Listing choice, independent-owner response/acceptance/fulfilment, customer cancellation, finite Listing capacity, rental duration/extensions, returns and asset downtime, with common-random-number policy comparison. Version 0.10.0 adds time-varying hourly/weekday Poisson demand, de-duplicated physical asset identity across multiple Listings, owner-wide shared capacity limits, and per-asset/temporal simulation reports. Version 0.11.0 adds explicit-exposure temporal calibration from request timestamps, category/zone/channel-specific Kaplan-Meier duration profiles applied to Listings, right-censored residual-tail handling in the event simulator, and a provenance-aware calibration bundle/CLI with source-file SHA-256 fingerprints and row counts. Version 0.12.0 adds aggregate multi-zone and multi-period asset rebalancing plus transfer-lane calibration and physical-asset movement events in the simulator. Version 0.13.0 maps fixed aggregate moves to unique physical asset IDs, routes paired pickups/deliveries over a homogeneous vehicle fleet, and exports a schedule that reserves the asset at pickup start, departs after loading and releases it after destination unloading. Version 0.14.0 adds a bounded integrated multi-period MILP that jointly selects discrete owned-asset purchases, physical asset rental starts, zone-period inventory flows, vehicle route columns and unmet demand. It is globally optimal only over the complete generated route-column universe and the declared short-horizon assumptions; its shared wall-clock budget covers route generation plus the master MILP. Version 0.15.0 adds vehicle-specific route columns for a heterogeneous fleet. Version 0.16.0 extends the integrated MILP to multiple equipment categories sharing the same vehicle-period capacity, with per-category demand and inventory conservation, explicit vehicle-category compatibility, and route-level normalized-load, weight and volume limits. Version 0.17.0 extends each vehicle-period decision from one route to an ordered multi-trip daily schedule: every trip returns to the common depot, is re-solved at its actual departure time, observes vehicle-specific depot turnaround and driver-rest intervals, and charges vehicle activation once per day while driver cost spans the paid shift until the final return. Version 0.18.0 adds discounted asset lifecycle economics: explicit acquisition/installation, maintenance, expected repair, insurance, downtime opportunity cost, disposal and residual value; full-life NPV and equivalent monthly/daily ownership cost; separate straight-line management depreciation; and optional integration of daily equivalent ownership cost into the purchase-candidate objective while keeping capex in the capital-budget constraint. Version 0.19.0 adds a repairable-asset reliability estimator from asset-service events, with Poisson failure-rate intervals, MTBF/MTTR and historical availability, plus an explicit discounted-cost comparison of continue/repair/replace alternatives with analyst-supplied post-action assumptions. Version 0.20.0 connects asset-specific in-rental breakdown and corrective-repair events to the discrete-event simulator, attributes repair costs to the platform or independent owner, and adds a provenance-aware adapter from the 0.19 estimator. Version 0.21.0 adds skill-constrained preventive-maintenance scheduling under shared daily team-hour capacity and applies completed maintenance windows to the operational simulator with explicit analyst-supplied effectiveness assumptions. Version 0.22.0 adds normalized condition-index assessment with freshness/trend diagnostics and analyst-calibrated hazard multipliers, plus a joint preventive-maintenance and spare-parts MILP that selects task timing/team, supplier order quantities/day, lead-time arrivals, daily supplier capacity and inventory safety-stock balances. Version 0.23.0 adds a two-stage stochastic spare-parts MILP: regular orders are common first-stage decisions while emergency procurement, scenario inventory, corrective/planned spare shortages and safety-stock recourse vary after finite demand/delivery scenarios are revealed; optional CVaR penalizes tail recourse cost. Version 0.24.0 adds a multistage stochastic scenario-tree MILP for spare-parts planning. Each information node owns one decision set, so orders and inventory decisions are shared by all descendants and non-anticipativity is enforced by construction; supplier delays/failures and corrective demand are revealed day by day, with branch-specific recourse and path-wise CVaR. A rolling-horizon operating protocol is documented: reconcile current stock/open orders and re-root the tree daily; live ERP/PO execution remains external.

Given demand cohorts already split between owned and third-party listings, third-party capacity, prices, costs, lead times, turnaround, capital budget, and lifecycle assumptions, the portfolio model chooses how many owned assets to purchase at time zero and how much demand to fulfil in each cohort to maximize pre-tax, unlevered, nominal management cash-flow NPV before working capital.

This is conditional on supplied inputs. The deterministic portfolio model still does **not** infer how buying more owned equipment changes the channel mix or how commission changes alter owner participation. The 0.7 scenario optimizer requires analyst-prepared joint demand/supply states and does not estimate their probabilities from raw history. The 0.5 choice model estimates observational preference associations; it is not causal price elasticity and does not correct for endogenous prices, selective exposure, or ranking policy. The 0.6 supplier model reports descriptive rates only for offers actually sent; it is not a causal commission-response model and does not generalize to uncontacted owners.

## 0.22 condition-based assessment and spare-aware maintenance

Version 0.22 adds a normalized asset-condition assessment with evidence freshness, trend diagnostics and an explicitly analyst-calibrated hazard multiplier. It also adds a deterministic joint MILP for preventive-maintenance task/team/day assignment, spare-parts procurement, supplier lead times, shared supplier daily capacity, inventory conservation and safety stock. The condition-to-hazard curve is not learned from raw sensors and is not a causal maintenance-effect estimate; missing or stale readings remain unknown. The optimizer minimizes total resource-system cost, not platform-only profit. See `docs/MEPO_0.22_CONDITION_BASED_SPARES.md` and `docs/MEPO_0.22_TEAM_DATA_HANDOFF_FA.md`.

## 0.21 preventive-maintenance scheduling

Version 0.21 adds a skill-constrained preventive-maintenance MILP over day/team assignments, with shared technician-hour capacity across equipment categories, optional deferral, expected corrective-failure cost before/after maintenance, and explicit post-maintenance hazard assumptions. Its selected schedule can be applied to the event simulator: an idle asset is blocked for the planned window and receives the new failure-rate multiplier only after successful completion; a window that finds an occupied or transferring asset is reported as missed and is not automatically rescheduled. The day-level exposure and pooled-crew assumptions are documented in `docs/MEPO_0.21_PREVENTIVE_MAINTENANCE_SCHEDULING.md`.

## What the completed framework is intended to solve

A calibrated decision framework for:

1. demand, rental-duration, returns, and lost-demand estimation;
2. customer choice between owned and independent listings;
3. supplier participation, capacity reliability, and response to commissions/incentives;
4. owned-asset pricing and lifecycle economics;
5. owned-versus-third-party capacity portfolio and procurement timing;
6. multi-period inventory, replenishment, maintenance, and turnaround;
7. delivery/collection routing and logistics capacity planning;
8. cash flow, NPV, working capital, downside risk, and sensitivity;
9. stochastic/robust optimization and digital-twin policy experiments;
10. game-theoretic marketplace policy and incentive design.

The long-run objective is to maximize the platform's risk-adjusted economic value while respecting capital, capacity, service, quality, and safety constraints. Platform profit, supplier economics, customer outcomes, and marketplace welfare are reported separately.

## Repository guide

- `mepo/` — reusable analytical models.
- `schemas/` — input and result contracts.
- `examples/` — reproducible toy scenarios.
- `tests/` — unit, adversarial, property, and oracle tests.
- `data/synthetic/` — synthetic test data; not market evidence.
- `data/templates/` — templates for approved real-data preparation.
- `experiments/` — real-data and synthetic experiment workspaces.
- `docs/governance/` — mission, workflow, and repository conventions.
- `docs/` — model specifications and technical documentation.
- `reports/` — audit and decision reports.
- `outputs/` — reproducible example outputs.

Read first: `docs/governance/PROJECT_MISSION.md`, `docs/governance/RESEARCH_WORKFLOW.md`, `docs/MEPO_GOVERNANCE.md`, `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`, `docs/MEPO_0.6_SUPPLIER_RELIABILITY.md`, and `docs/MEPO_0.7_INTEGRATED_SOURCING.md`, `docs/MEPO_0.7_DATA_PACK_INDEX_FA.md`, `docs/MEPO_0.8_DISTRIBUTIONALLY_ROBUST_SOURCING.md`, `docs/MEPO_0.9_EVENT_SIMULATION.md`, `docs/MEPO_0.10_SHARED_ASSETS_AND_TEMPORAL_DEMAND.md`, `docs/MEPO_0.10_ACCEPTANCE_CRITERIA.md`, and `docs/MEPO_0.10_TEST_RESULTS.md`, `docs/MEPO_0.11_EMPIRICAL_SIMULATION_CALIBRATION.md`, `docs/MEPO_0.11_ACCEPTANCE_CRITERIA.md`, and `docs/MEPO_0.11_TEST_RESULTS.md`, `docs/MEPO_0.12_GEOGRAPHIC_REBALANCING.md`, `docs/MEPO_0.12_TEAM_DATA_HANDOFF_FA.md`, `docs/MEPO_0.13_ASSET_LEVEL_VEHICLE_ROUTING.md`, `docs/MEPO_0.13_TEAM_DATA_HANDOFF_FA.md`, and `docs/MEPO_0.13_ACCEPTANCE_CRITERIA.md`, and `docs/MEPO_0.13_TEST_RESULTS.md`, and `docs/MEPO_0.14_INTEGRATED_MULTI_PERIOD_OPERATIONS.md`, `docs/MEPO_0.15_HETEROGENEOUS_FLEET_INTEGRATION.md`, and `docs/MEPO_0.16_MULTICATEGORY_SHARED_FLEET.md`, `docs/MEPO_0.17_MULTI_TRIP_FLEET_SCHEDULING.md`, `docs/MEPO_0.18_ASSET_LIFECYCLE_ECONOMICS.md`, `docs/MEPO_0.18_TEAM_DATA_HANDOFF_FA.md`, `docs/MEPO_0.18_ACCEPTANCE_CRITERIA.md`, `docs/MEPO_0.18_TEST_RESULTS.md`, the 0.19 reliability/maintenance specification, handoff, acceptance criteria and test results, and `docs/MEPO_0.20_RELIABILITY_AWARE_OPERATIONAL_TWIN.md`, `docs/MEPO_0.20_TEAM_DATA_HANDOFF_FA.md`, `docs/MEPO_0.20_ACCEPTANCE_CRITERIA.md`, and `docs/MEPO_0.20_TEST_RESULTS.md`, `docs/MEPO_0.21_PREVENTIVE_MAINTENANCE_SCHEDULING.md`, `docs/MEPO_0.21_TEAM_DATA_HANDOFF_FA.md`, `docs/MEPO_0.21_ACCEPTANCE_CRITERIA.md`, and `docs/MEPO_0.21_TEST_RESULTS.md`.

## Reproduce the current baseline

```bash
python -m pip install -c constraints.txt -e '.[test]'
python -m examples.portfolio.build_toy_scenario
python -m examples.portfolio.run_toy_portfolio
python -m examples.portfolio.run_toy_sensitivity
python -m examples.estimation.generate_synthetic_estimation_data
python -m examples.estimation.run_synthetic_estimators
python -m examples.estimation.run_synthetic_choice_estimator
python -m examples.estimation.run_synthetic_supplier_estimator
python -m examples.portfolio.build_toy_stochastic_sourcing_scenario
python -m examples.portfolio.run_toy_stochastic_sourcing
python -m examples.portfolio.assemble_sourcing_scenario --help
python -m examples.portfolio.run_integrated_sourcing --help
python -m scripts.export_sourcing_schemas
python -m examples.simulation.build_synthetic_scenario
python -m examples.simulation.run_synthetic_digital_twin
python -m examples.simulation.calibrate_from_history --help
python -m examples.simulation.assemble_simulation_config --help
python -m examples.simulation.run_simulation --help
python -m examples.simulation.build_asset_reliability_policies --help
python -m examples.simulation.run_reliability_aware_demo
python -m scripts.export_simulation_schemas
python -m examples.operations.build_toy_asset_transfer_routing
python -m examples.operations.run_asset_transfer_routing --input data/synthetic/transfers/asset_transfer_routing_scenario_0_13.json --output-dir outputs/0.13/asset_transfer_routing
python -m examples.operations.assemble_asset_transfer_routing --help
PYTHONPATH=. python scripts/export_transfer_routing_schemas.py
# After the team prepares a de-identified P0 batch:
python -m examples.estimation.validate_real_data --data-dir /path/to/estimation-csvs --metadata /path/to/observation_metadata.json
python -m examples.estimation.run_real_data_estimators --data-dir /path/to/estimation-csvs --metadata /path/to/observation_metadata.json --output-dir /path/to/estimation-results
python -m examples.inventory.run_toy_inventory
python -m pytest -q
pytest -q
```

## MEPO 0.4–0.6 estimation baseline

The estimation layer reports descriptive demand rates, Kaplan-Meier rental-duration summaries, an observational listing-choice model with a no-purchase alternative, and descriptive supplier offer-response/fulfillment reliability. The choice estimator uses actual exposure records and excludes unresolved decision sets. The supplier estimator separates owner response from later fulfillment; customer/platform cancellations are not counted as owner failures. Its exact binomial intervals are event-level and not cluster-adjusted for repeat offers to the same owner. Neither choice nor supplier coefficients/rates are causal policy effects. For real data, follow `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`, `docs/MEPO_0.5_CHOICE_ESTIMATION.md`, `docs/MEPO_0.6_SUPPLIER_RELIABILITY.md`, `docs/MEPO_0.6_ACCEPTANCE_CRITERIA.md`, and the Persian team handoffs.

python -m examples.economics.run_asset_reliability_estimator --help
python -m examples.economics.run_maintenance_decisions --help
python -m examples.economics.run_reliability_maintenance_demo
python -m scripts.export_reliability_maintenance_schemas

## Evidence and decision-readiness warning

All published toy portfolio numbers are synthetic. Solver optimality only certifies the implemented deterministic model under its supplied data and stated formulation. It does not certify forecast quality, customer response, supplier response, accounting policy, medical suitability, or actual profitability. Before recommending real asset purchases or changing supplier policy, use reconciled real data and the collection specifications in `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md` and `docs/MEPO_0.6_SUPPLIER_RELIABILITY.md`.


## MEPO 0.7 — Integrated stochastic sourcing (historical baseline)

`mepo.economics.stochastic_sourcing.solve_integrated_sourcing` chooses one owned-equipment purchase plan before uncertainty is revealed and scenario-specific fulfilment quantities after each joint demand/supplier-capacity state is observed. It maximizes expected NPV less a configurable CVaR penalty on shortfall against a target NPV. Customer-selected listing channels remain fixed; owner asking prices are not changed; 3P capacity is an exogenous net envelope within each state.

The scenario probabilities and joint-state construction are analyst inputs. CSV templates can be assembled into the canonical JSON input with `examples.portfolio.assemble_sourcing_scenario`; prepared inputs can be solved with `examples.portfolio.run_integrated_sourcing`. MEPO does not automatically infer joint dependence from 0.4 demand, 0.5 choice and 0.6 supplier reports. The perfect-information recourse assumption, aggregate supplier capacity, CVaR target/weight and other limitations are documented in `docs/MEPO_0.7_INTEGRATED_SOURCING.md`, and `docs/MEPO_0.7_DATA_PACK_INDEX_FA.md`. Prepared-model input templates are under `data/templates/sourcing_*`; they are not raw-event collection forms. The business team should continue collecting the raw P0 tables, actual listing exposures and actual supplier offer events.


## MEPO 0.8 — Distributionally robust sourcing and service chance constraints

`mepo.economics.stochastic_sourcing.solve_integrated_sourcing` now maximizes worst-case expected NPV over a user-supplied interval-simplex ambiguity set for joint demand/supplier states, less a CVaR shortfall penalty still evaluated under nominal probabilities. Each state may specify paired `probability_lower_bound` and `probability_upper_bound`; absent bounds collapse to the nominal probability, preserving 0.7 behavior. The robust distribution is solved exactly for the supplied box-simplex set.

An optional system-level service chance constraint requires both `minimum_system_fulfilment_rate` and `chance_constraint_epsilon`. It uses binary state failure indicators and the conservative bound `sum(upper_probability_bound[state] for failed states) <= epsilon`. This is a sufficient robust guarantee, not the exact worst-case failure probability, and can be stricter. The chance constraint applies to aggregate scenario demand, in addition to any cohort-specific hard minimum fulfilment floors.

`compare_nominal_and_robust_sourcing` compares (1) a deterministic reference-state purchase policy selected on the highest-probability joint state (or a user-selected state), then evaluated over the full state set with fixed purchases; (2) a nominal stochastic policy with probabilities fixed at their nominal values; and (3) the interval-distributionally robust policy. The deterministic reference is not an expected-value/mean-state approximation.

Probability bounds are analyst-specified ambiguity bounds, not automatically estimated confidence intervals. Scenario construction, joint dependence, and calibration must be documented. CVaR remains nominal-probability CVaR in 0.8. See `docs/MEPO_0.8_DISTRIBUTIONALLY_ROBUST_SOURCING.md` and the Persian handoff in `docs/MEPO_0.8_TEAM_DATA_HANDOFF_FA.md`.


## MEPO 0.9 — Discrete-event operational simulation (historical baseline)

Version 0.9 introduced the event queue for arrivals, fixed-Listing choice, owner response, delivery, rental, return and maintenance. Its Listing-level asset pools and stationary Poisson process are superseded by the 0.10 shared-asset and temporal-arrival layer below. The management contribution boundary and analytical-only scope remain unchanged. See `docs/MEPO_0.9_EVENT_SIMULATION.md` for the historical design record.

## MEPO 0.10 — Shared physical assets and time-varying demand

`mepo.simulation.run_simulation` now supports piecewise-constant non-homogeneous Poisson arrivals with 24 hourly and seven weekday multipliers. Each profile is arithmetic-mean normalized to one, preserving `arrivals_per_day` as the average daily rate over the full weekly cycle. `start_weekday_index` anchors all segments to the same calendar weekday.

Listings may share stable `physical_asset_ids`. The simulator maintains one availability calendar per unique physical asset, so the same physical unit cannot be rented simultaneously through more than one Listing. Supplier policies may set `shared_capacity_units`, an upper bound on concurrent capacity across all Listings belonging to that owner. If omitted, the ceiling defaults to the count of distinct registered assets for that owner. Physical-asset pool failures and owner-wide capacity failures are reported separately.

Reports include unique-asset utilization, per-physical-asset deliveries/occupancy/downtime, owner shared-capacity utilization, and hourly/weekday arrivals across replications. Policy comparisons require identical segment rates, hourly/weekday profiles and start weekday to preserve common random numbers. Per-Listing utilization remains a Listing-level attribution; when physical assets are shared, its denominator overlaps across Listings and must not be summed. The system-wide asset utilization denominator counts unique physical assets only.

The arrival process is still a piecewise-constant Poisson process: it does not model burst clustering, state-dependent or correlated arrivals. Temporal multipliers must be estimated from time-stamped, de-identified requests; synthetic profiles must never be treated as evidence. Asset identity must be reconciled to physical inventory and a single service segment. Shared owner capacity is fixed and does not model owner allocation/acceptance strategy. See `docs/MEPO_0.10_SHARED_ASSETS_AND_TEMPORAL_DEMAND.md` and `data/templates/simulation/README_FA.md`.


## MEPO 0.11 — Empirical simulation calibration

The 0.11 calibration CLI connects the 0.4 de-identified request and rental-episode records to the 0.10 event simulator. Temporal arrivals are estimated from explicit category × zone × local-date × hour exposure, with timezone-aware timestamps, a regularized multiplicative Poisson hour/weekday model and diagnostics for coverage, identifiability and convergence. Rental durations are estimated with category × zone × ownership-channel Kaplan–Meier curves and attached to Listings. Remaining survival mass after the last observed support is not extrapolated; the corresponding physical unit remains occupied through the simulation horizon. Competing terminal events are excluded and reported. The model still uses fixed 24-hour simulation days, static service zones and no cross-zone transfers, DST clock changes, holiday/seasonal effects or hour-by-weekday interactions. A non-converged fit is explicitly flagged and must be treated as provisional. See `docs/MEPO_0.11_EMPIRICAL_SIMULATION_CALIBRATION.md` and the Persian handoff `docs/MEPO_0.11_TEAM_DATA_HANDOFF_FA.md`.


## MEPO 0.12 — Geographic asset rebalancing

Version 0.12 adds a single-equipment-category, time-expanded multi-zone rebalancing MILP and pre-scheduled physical asset transfers in the event simulator. A transfer makes a unique physical asset unavailable while it is in transit; arrival unlocks the asset only in the destination service zone. Multi-zone Listings may reference the same physical asset only with an explicit initial location, and the shared physical-asset / owner-capacity constraints from 0.10 remain active. Historical movements are represented separately by `AssetTransferEventRecord`.

The aggregate optimizer minimizes transfer costs, unmet-demand penalties and inventory holding costs subject to integer inventory conservation and lane-period capacities. It uses explicit zone-period demand coverage and rounds travel time up to whole planning periods. Its global-optimality claim is limited to the declared aggregate flow model; it does not assign physical IDs or optimize vehicle routes. The event simulator consumes a separately prepared physical-asset schedule; no automatic optimizer-to-dispatch adapter exists yet.

Use `data/templates/estimation/asset_transfer_events_template.csv` for actual transfer history, `data/templates/simulation/transfer_lanes_template.csv`, `asset_initial_locations_template.csv` and `scheduled_asset_transfers_template.csv` for analyst-prepared event simulation scenarios, and `data/templates/rebalancing/geographic_rebalancing_scenario_template.json` for an aggregate single-category solve. See `docs/MEPO_0.12_GEOGRAPHIC_REBALANCING.md` and `docs/MEPO_0.12_TEAM_DATA_HANDOFF_FA.md`. Synthetic examples are software-validation fixtures only.


Historical completed transfer records can be summarized by equipment category and directed origin-destination pair using `python -m examples.estimation.calibrate_transfer_lanes`. The descriptive output reports status counts and observed travel-time, distance and actual-cost quantiles, plus source SHA-256 provenance and small-sample warnings. It does not automatically approve or construct optimizer lanes; the analyst must review sample size, payer/contract semantics and whether observed movements are representative.


## MEPO 0.13 — Asset-level transfer and vehicle routing

Version 0.13 adds the adapter between the 0.12 aggregate geographic rebalancing MILP and physical dispatch planning. Each aggregate unit move is mapped to a distinct physical `asset_id`, subject to exact zone-inventory reconciliation, asset availability and explicit third-party owner authorization. The existing small-instance VRPTW solver creates paired pickup/delivery tasks, enforces vehicle capacity, shift windows, pickup-before-delivery and the lane minimum travel time. A static directed road matrix may replace the Euclidean travel approximation. The resulting `simulation_schedule.json` is directly compatible with the event simulator.

The schedule distinguishes three timestamps: `asset_lock_time_hours` reserves the device from the start of pickup/loading service; `departure_time_hours` is the vehicle departure after loading; `planned_arrival_time_hours` is destination unloading completion. The simulator blocks new rentals from the lock time, marks the asset in transit at departure and releases it only at planned arrival. Older schedules without a lock time retain legacy departure-time locking.

The routing adapter remains sequential: it does not re-optimize aggregate quantities from 0.12. Asset selection is a deterministic greedy step, not a jointly optimized subset-selection model; an infeasibility result is scoped to the selected assets and does not prove that every alternative eligible subset is infeasible. It is limited to one equipment category, 24-hour planning periods, homogeneous vehicles, one route per vehicle per daily batch, and at most nine physical transfers (18 tasks) per batch. It does not model live dispatch, reloads, multiple trips, driver breaks, heterogeneous fleets or time-dependent traffic. Aggregate lane cost and vehicle route cost remain separate due possible accounting overlap. See `docs/MEPO_0.13_ASSET_LEVEL_VEHICLE_ROUTING.md`, `docs/MEPO_0.13_TEAM_DATA_HANDOFF_FA.md`, and `data/templates/vehicle_routing/README_FA.md`. Synthetic examples are software tests only.


## MEPO 0.14 — Integrated multi-period operations optimization

`mepo.operations.integrated.solve_integrated_operations` combines discrete owned-asset purchase candidates, unique physical-asset inventory states, zone-period service starts, unmet-demand variables, directed asset movements and exact small-instance single-vehicle VRPTW route columns in one bounded MILP. A movement selected in period `t` becomes available in the destination at opening of `t+1`; arrivals are not used to serve same-period demand. Existing assets cannot be transferred while occupied by a rental, including a rental already in progress at the horizon boundary. Every asset supplies a platform net contribution per fulfilled rental; the objective credits this contribution against purchase, transport and unmet-demand costs. Vehicle route cost and non-vehicle lane cost remain separate to guard against double-counting.

The model is limited to one equipment category, 1–7 daily periods, one depot, homogeneous fleet, static directed travel, at most eight authorized asset×lane options and route columns of at most three moves. Rental duration is deterministic in whole periods. Route subsets must be solved to optimality; if the full column universe cannot be generated within the shared `time_limit_seconds`, the model stops rather than optimizing an incomplete universe. A positive final MIP gap is disclosed and is not described as an exact mathematical optimum. It is not a live dispatch or purchasing system. See `docs/MEPO_0.14_INTEGRATED_MULTI_PERIOD_OPERATIONS.md`, `docs/MEPO_0.14_TEAM_DATA_HANDOFF_FA.md` and `data/templates/integrated_operations/README_FA.md`. Synthetic examples are software-validation fixtures only.

```bash
python -m examples.operations.build_toy_integrated_operations
python -m examples.operations.run_integrated_operations \
  --input data/synthetic/integrated/integrated_operations_scenario_0_14.json \
  --output-dir outputs/0.14/integrated_operations
python -m examples.operations.assemble_integrated_operations --help
PYTHONPATH=. python scripts/export_integrated_operations_schemas.py
python -m examples.operations.build_toy_multi_category_integrated
python -m examples.operations.run_toy_multi_category_integrated
```


## MEPO 0.15 — Heterogeneous fleet integration

The integrated multi-period operations MILP now generates vehicle-specific route columns. Vehicles may differ in capacity, shift window, fixed activation cost, distance cost and driver hourly cost. The master model selects routes by `vehicle_id` and enforces at most one route per vehicle per 24-hour planning period. The model remains limited to one equipment category per solve; cross-category shared fleet capacity is deferred. See `docs/MEPO_0.15_HETEROGENEOUS_FLEET_INTEGRATION.md`.


## MEPO 0.16 — Multi-category shared-fleet integrated optimization

The integrated operations MILP now includes multiple equipment categories in one solve. Demand and initial inventory are category-specific, while vehicle-period route capacity, lane-period limits, owner transfer limits and route costs are shared across categories. Each asset remains assigned to one category and can only serve demand of that category. Vehicle compatibility can be restricted explicitly with `supported_equipment_categories`. Vehicle load is checked along each generated route in normalized load units and, when supplied consistently, kg and m³. The strict CSV assembler accepts category × zone × period demand and category-by-zone initial inventory. Legacy single-category scenario inputs remain accepted.

The model requires a shared definition for `vehicle_load_units`; it is not safe to treat one wheelchair and one oxygen concentrator as one equivalent load unit without an operational conversion rule. If any vehicle declares a weight or volume ceiling, all vehicles and all transferable assets must supply the corresponding dimension. Empty vehicle category compatibility means no restriction was supplied and is treated permissively by the model; analysts must confirm this assumption.

In 0.16, the route-column generator was bounded to one selected route per vehicle-period. This historical baseline did not yet support multiple separate trips in one day. See `docs/MEPO_0.16_MULTICATEGORY_SHARED_FLEET.md` and its versioned handoff/acceptance documents. Synthetic demonstration results are software-validation fixtures only.

## MEPO 0.17 — Multi-trip shared-fleet scheduling

The integrated decision for a vehicle-period is now one ordered vehicle-day schedule that can contain up to three separate depot-to-depot trips. Each later trip is re-solved at its actual departure time after the previous depot return, vehicle-specific `depot_turnaround_min` and `driver_rest_between_trips_min`. Vehicle activation is charged once per day; distance cost covers all trips; driver cost covers the declared paid span until final return. The strict fleet CSV template adds the two per-vehicle time fields and the assembler retains compatibility with the exact legacy 0.16 fleet header. `max_trip_schedule_columns_per_vehicle_period` caps candidate generation; a cap breach rejects the scenario rather than solving an incomplete universe. The driver-rest and depot turnaround intervals are sequential, not overlapping.

Run the synthetic example:

```bash
python -m examples.operations.build_toy_multi_trip_fleet
python -m examples.operations.run_integrated_operations \
  --input data/synthetic/integrated/integrated_operations_scenario_0_17_multi_trip.json \
  --output-dir outputs/0.17/multi_trip_fleet
```

The example schedules two categories on one vehicle in two trips. `vehicle_trip_schedules.csv` is the trip-level timing audit; `route_loads.csv`, `asset_moves.csv` and `simulation_schedule.json` preserve `trip_number`. The model remains deterministic, uses one depot and static travel, and does not include a legal continuous-driving break calendar, multiple depots, stochastic traffic, or live dispatch. It retains one cost-minimal VRPTW trip route per movement subset/departure rather than the full Pareto frontier of alternative route timings; optimality is scoped to the generated schedule universe. See `docs/MEPO_0.17_MULTI_TRIP_FLEET_SCHEDULING.md`, `docs/MEPO_0.17_TEAM_DATA_HANDOFF_FA.md`, and `docs/MEPO_0.17_ACCEPTANCE_CRITERIA.md`. Synthetic outputs are software-validation fixtures only.


## MEPO 0.18 — Asset lifecycle economics

The optional `asset_lifecycle_profiles.csv` analyst input values platform-owned assets using discounted lifecycle cash flows. It requires explicit acquisition and installation cost, useful life, residual value, discount rate, planned maintenance, expected repair, insurance, expected downtime/opportunity cost and disposal cost. The full-life NPV is reported alongside equivalent monthly/daily ownership cost and straight-line management depreciation.

When profiles are supplied, all discrete purchase candidates must have one matching profile. The capital budget includes acquisition plus installation, while the integrated daily operating objective charges the equivalent daily ownership cost from the asset's availability period through the planning horizon. Actual capex is reported separately; depreciation is not charged a second time. Existing owned-asset profiles are valuation-only because retirement/replacement decisions are not part of the 0.18 MILP.

Do not double count: in lifecycle mode, `platform_net_contribution_per_rental_toman` must exclude the lifecycle profile's maintenance, repair, insurance and downtime opportunity-cost components. Reconcile downtime opportunity cost against unmet-demand penalties. Profiles are analyst inputs and must not be populated with guessed zeros. See `docs/MEPO_0.18_ASSET_LIFECYCLE_ECONOMICS.md`, `docs/MEPO_0.18_TEAM_DATA_HANDOFF_FA.md`, `docs/MEPO_0.18_ACCEPTANCE_CRITERIA.md`, `docs/MEPO_0.18_TEST_RESULTS.md`, and `docs/MEPO_0.18_DATA_PACK_INDEX_FA.md`. Synthetic examples are software-validation fixtures only.

Run the lifecycle-aware synthetic example with:

```bash
python examples/operations/build_toy_asset_lifecycle_integrated.py
python -m examples.operations.run_integrated_operations \
  --input data/synthetic/integrated/integrated_lifecycle_scenario_0_18.json \
  --output-dir outputs/0.18/asset_lifecycle_demo
```


## MEPO 0.19 — Empirical asset reliability and maintenance decisions

Version 0.19 estimates repairable-asset failure rates from `asset_registry.csv` and `asset_service_events.csv`. It uses observed operating exposure, unions overlapping service downtime, treats ongoing service episodes as right-censored, reports exact Poisson rate confidence intervals, and reports MTBF/MTTR and historical availability by asset and equipment-model/channel group. `first_listed_at` is preferred as the operating exposure start; `acquired_at` is a warned fallback. No repair events means MTBF is `null` and the positive upper confidence bound is retained.

The separate maintenance decision model compares an explicit continue baseline with analyst-provided repair and replacement options over a discounted horizon. The baseline can be built from the empirical reliability estimate; repair/replacement failure rates are explicit assumptions and are not inferred as causal effects. A minimum expected availability floor can rule out otherwise lower-cost options.

The new estimator and decision CLIs are `examples.economics.run_asset_reliability_estimator` and `examples.economics.run_maintenance_decisions`. The synthetic end-to-end demo is `examples.economics.run_reliability_maintenance_demo`. Team operations should continue filling the existing `asset_registry` and `asset_service_events` templates; `maintenance_options` and its metadata are analyst-prepared, not operational data-entry forms.

**Scope boundary:** 0.19 does not yet inject stochastic breakdown/repair events into the discrete-event simulator or change availability inside the integrated operations MILP. Constant-rate Poisson assumptions, event-record quality, MTTR censoring, missing third-party repair records, and possible repair-event double counting are documented. See `docs/MEPO_0.19_ASSET_RELIABILITY_MAINTENANCE.md`, `docs/MEPO_0.19_TEAM_DATA_HANDOFF_FA.md`, `docs/MEPO_0.19_ACCEPTANCE_CRITERIA.md`, and `docs/MEPO_0.19_DATA_PACK_INDEX_FA.md`. Synthetic fixtures are software-validation examples only.


## MEPO 0.20 — Reliability-aware operational digital twin

Version 0.20 adds per-physical-asset in-rental failure and corrective-repair events to the discrete-event simulator. Failure clocks advance only during active rental operating hours; recurrent failures can occur after repair. Response delay, repair duration and post-repair checks are explicit asset-level inputs. A failure remains attached to the selected physical asset and does not silently substitute another Listing. Repairs that outlast the customer rental extend the asset and third-party owner-capacity block through repair completion and ordinary post-return service. Repair cost is attributed separately to platform or owner.

The `build_asset_reliability_policies` adapter converts 0.19 per-asset rate and MTTR estimates into simulator policies. It defaults to the upper Poisson confidence bound, requires analyst-supplied repair costs and cost bearers, requires owner mapping for third-party assets, and requires an explicit repair-duration override when no completed repairs exist. The adapter output JSON is accepted directly by `assemble_simulation_config --asset-reliability-policies`. An alternative CSV input template is also published. Mixed-provenance estimates are labelled `analyst_assumption` rather than fully observed.

To reproduce the synthetic demonstration:

```bash
python -m examples.economics.run_reliability_maintenance_demo
python -m examples.simulation.build_asset_reliability_policies \
  --reliability-report outputs/0.19/reliability_maintenance/asset_reliability_report.json \
  --asset-estimates outputs/0.19/reliability_maintenance/asset_reliability_by_asset.csv \
  --policy-economics outputs/0.20/reliability_aware_demo/policy_economics_synthetic.json \
  --output outputs/0.20/reliability_aware_demo/asset_reliability_policies_from_0_19.json
python -m examples.simulation.run_reliability_aware_demo
```

**Scope boundary:** the hazard is homogeneous exponential per active rental hour; no idle failures, age/degradation, failure modes, common-cause events, technician dispatch, spare-parts inventory, customer refund/compensation, replacement equipment or insurance recovery are modelled. A missing policy disables failures for that asset; it is not an estimated zero rate. Repair cost is a management simulation cost, not statutory accounting. See `docs/MEPO_0.20_RELIABILITY_AWARE_OPERATIONAL_TWIN.md`, `docs/MEPO_0.20_TEAM_DATA_HANDOFF_FA.md`, `docs/MEPO_0.20_ACCEPTANCE_CRITERIA.md`, and `docs/MEPO_0.20_TEST_RESULTS.md`. All 0.20 examples remain synthetic software-validation fixtures.

## MEPO 0.22 — Condition-Based Maintenance and Spare Parts

See `docs/MEPO_0.22_CONDITION_BASED_SPARES.md`.


## MEPO 0.23 — Two-stage stochastic spare-parts recourse

Version 0.23 extends the deterministic 0.22 spare-aware maintenance MILP into a finite-scenario two-stage stochastic model. Regular supplier orders are common first-stage decisions across all scenarios. After a complete uncertainty scenario is revealed, the model chooses emergency orders and scenario-specific inventory, planned/corrective spare shortages and safety-stock shortfall. Supplier shocks can be on-time, delayed or failed; a missing shock means nominal delivery. CVaR of recourse cost is reported and can be weighted in the objective with `risk_aversion_lambda`.

A fixed 0.21/0.22 `PreventiveMaintenancePlan` can be passed in and its scheduled maintenance part requirements are consumed on the selected days. Run the synthetic example with `python -m examples.economics.run_stochastic_spares_demo`, or solve an analyst JSON scenario with `python -m examples.economics.run_stochastic_spare_planner --scenario path/to/scenario.json --output-dir outputs/stochastic_spares`.

**Scope boundary:** this is a two-stage perfect-information recourse model, not a multistage policy with gradual daily information arrival. It assumes emergency suppliers deliver at their declared lead time; regular orders remain paid if failed; no inter-location part transfer or scenario-specific maintenance rescheduling is included. Scenario probabilities, delivery shocks, corrective demand and costs are analyst inputs, not automatically estimated. All released demos are synthetic software-validation fixtures. See `docs/MEPO_0.23_STOCHASTIC_SPARE_RECOURSE.md` and `docs/MEPO_0.23_TEAM_DATA_HANDOFF_FA.md`.


## MEPO 0.24 — Multistage stochastic spare-parts planning

Version 0.24 replaces 0.23's two-stage perfect-information recourse with a finite scenario-tree policy model. Each node represents information available at the start of its day; order decisions are created once per node and inherited by descendants, enforcing non-anticipativity structurally. Corrective spare demand and regular-supplier delivery outcomes are revealed over time. A delayed/failed supplier outcome affects orders due on that nominal arrival day and propagates only down the relevant branch.

For rolling-horizon replanning, committed purchase orders from the previous horizon are carried through `initial_open_orders`: pending regular orders remain exposed to their future due-day shock, delayed orders preserve a revised expected arrival, and failed orders generate no receipt. Their historical procurement cost is sunk and is not counted again. Node inventory projections report receipts and in-transit regular/emergency quantities; the CLI exports `open_orders_carried_forward.csv` for reconciliation.

Run the synthetic demo with `python -m examples.economics.run_multistage_spares_demo`, or solve an analyst-prepared JSON tree with `python -m examples.economics.run_multistage_spare_planner --scenario path/to/scenario.json --output-dir outputs/0.24/multistage_spares`. Four CSV templates under `data/templates/multistage_spares/` support scenario preparation and audit, but the CLI currently reads the complete JSON scenario directly.

**Scope boundary:** this is a finite analyst-authored scenario-tree policy optimizer. It does not connect to a live ERP or issue purchase orders. Daily rolling-horizon use requires external inventory/open-order reconciliation and a newly rooted tree. Emergency suppliers are assumed dependable; fixed preventive-maintenance timing is retained; inter-location spare transfers and automatic scenario/probability generation are not modelled. Synthetic fixtures validate software behaviour only. See `docs/MEPO_0.24_MULTISTAGE_STOCHASTIC_SPARES.md`, `docs/MEPO_0.24_TEAM_DATA_HANDOFF_FA.md`, and `docs/MEPO_0.24_TEST_RESULTS.md`.


## Ownership and development

**Project owner and maintainer:** `ThinkOutSideTheBlock`. AI-assisted tools supported parts of implementation, documentation, testing, and repository recovery. The project maintainer is responsible for technical decisions, integration, review, and releases.
