# Changelog

## 1.0.0 — Integrated Decision Research Framework

- Completed the roadmap increments 0.26–1.0 as separately validated analytical modules and an evidence-aware composition report.
- Added empirical outsourced-service timeline contracts, canonical cost-event links, stage-specific Aalen–Johansen cumulative incidence with right censoring/competing events, SLA reporting, explicit rework counts, and conservative actual-cost eligibility (0.26).
- Added multi-period platform-owned capacity purchase/replacement MILP with shared first-stage purchases, scenario recourse, service-state shocks, commitment priority and optional CVaR; third-party capacity remains external (0.27).
- Added a multi-location adapter that evaluates the existing integrated positioning/transfer/fleet solver under exogenous asset service-return availability scenarios (0.28).
- Added separate 1P/3P marketplace economics, owner remittance and margin, customer cash outcomes, and qualified non-causal surplus proxies (0.29).
- Added stakeholder cash-transfer planning with NPV, lower-tail VaR/CVaR and cumulative funding-need reporting; settlement allocation and accrual rows are excluded from cash NPV (0.30).
- Added chronological holdout metrics, comparable-baseline comparisons, policy scenario comparisons, sensitivity summaries and failure diagnostics (0.31).
- Added the MEPO 1.0 integrated evidence package with phase hashes, readiness classification, guardrails and limitations.
- Added synthetic fixture generation, command-line demos, templates, JSON Schemas, acceptance documentation and phase-level tests.
- **Evidence boundary:** the bundled examples are synthetic software evidence only. This release does not claim real-market empirical validation, contractor performance validation, causal policy identification, or strategic equilibrium.
- Conditional scenario solutions in 0.27/0.28 use perfect information; they are not nonanticipative multi-stage operating policies.
- Contractor capacity, technician assignment, repair queues, repair execution, live booking/payment/procurement/dispatch and warehouse mutation remain outside scope.


## 0.25.0 — Asset Operational State Reconciliation

- Added strict snapshot contracts for physical assets, marketplace listings, rental commitments, and externally observed outsourced-repair service cases.
- Added one-state-per-physical-asset reconciliation, preserving the distinction between physical assets and multiple listings.
- Added explicit states for available, reserved, rented, failed, external service, awaiting release, retired, unknown, and data conflict.
- Added strict timestamp, ownership, uniqueness, and referential-integrity validation.
- Added conflict diagnostics for overlapping rentals and outsourced service, duplicate commitments, stale asset condition, and failed/retired asset commitments.
- Added an optional asset-state freshness threshold; no freshness rule is silently assumed.
- Added a JSON CLI, synthetic fixture, input/output JSON Schemas, tests, and an outsourced-repair architecture decision record.
- Removed non-English localization assets from the current source tree; technical documentation is maintained in English.
- Repair scheduling, technician assignment, and contractor queue optimization are outside the core operating boundary.

## 0.24.0 — Multistage Stochastic Spare Parts and Non-Anticipative Recourse

- Added a finite scenario-tree MILP in which each information node has a single shared decision-variable set; parent orders/inventory are inherited by all descendants, enforcing non-anticipativity by construction.
- Added day-by-day revelation of corrective spare demand and regular-supplier delivery outcomes, with delayed/failed arrivals applied only on the nominal arrival-day node and propagated down descendant paths.
- Added node-indexed regular and emergency orders, shared per-supplier/day capacity across SKUs, branch-specific inventory conservation, planned/corrective shortages, safety-stock deficits, in-transit open-order reporting and leaf-path cost reporting.
- Added root-level open-PO carry-forward (`pending`, known `delayed`, `failed`) for rolling-horizon replans; pre-horizon purchase costs remain sunk and are not double-counted.
- Added optional path-wise CVaR over full discounted path cost, including the fixed preventive-maintenance plan cost when supplied. CVaR remains diagnostic when risk aversion is zero.
- Added rolling-horizon operating protocol: each day reconcile current inventory/open orders/events and solve a newly rooted remaining-horizon tree. Live ERP connectivity and PO execution remain out of scope.
- Added strict Pydantic contracts, JSON CLI, CSV exports, synthetic branch-specific disruption demo, nine JSON Schemas, four CSV review templates, JSON scenario template, analyst guide, technical specification, acceptance criteria and tests.
- Limitations: finite analyst-authored tree; emergency supplier assumed dependable; fixed preventive-maintenance schedule; no cross-location spare transfers, partial supplier fills, live inventory integration, or automated replan orchestration.
- Synthetic outputs validate software behavior only and are not evidence of real supplier reliability or economic performance.

## 0.23.0 — Two-Stage Stochastic Spare Parts and Maintenance Recourse

- Added a two-stage MILP in which regular spare orders are shared first-stage decisions across all uncertainty scenarios.
- Added finite uncertainty scenarios for corrective spare demand and regular supplier delivery outcomes (`on_time`, `delayed`, `failed`).
- Added scenario-specific emergency procurement, supplier/day shared emergency capacity, inventory conservation, separate planned/corrective shortages and safety-stock shortfall penalties.
- Added optional CVaR risk aversion over scenario recourse cost; CVaR remains reported as a diagnostic even when risk aversion is disabled.
- Reused the fixed preventive-maintenance plan from 0.21/0.22 to derive planned spare consumption on selected service days.
- Added JSON scenario CLI, CSV exports, synthetic disruption demo, 11 JSON Schemas, four analyst CSV templates and versioned documentation.
- Limitations: two-stage perfect-information recourse (no daily within-scenario non-anticipativity), emergency suppliers assumed dependable, regular failed orders remain paid, no part transfers between depots, fixed maintenance dates, and scenario probabilities/shocks are analyst inputs.
- All demonstration costs, demand, probabilities and supplier disruptions are synthetic software fixtures.

## 0.22.0 — Condition-Based Assessment and Spare-Aware Maintenance

- Added normalized condition observations (0 = healthy, 1 = critical), freshness checks, warning/maintenance/critical statuses, a recent linear trend diagnostic and days-to-critical diagnostic.
- Added an explicitly analyst-calibrated condition-to-hazard multiplier and strict adapter into the 0.21 preventive-maintenance scenario. Missing or stale condition evidence is `unknown`; strict application refuses to invent a rate.
- Added a per-asset condition transformation for the 0.19 repairable-asset reliability output. It scales point estimates and baseline Poisson interval endpoints by an analyst multiplier; intervals are explicitly labelled transformed rather than refitted. Pooled group rates remain baseline and carry a warning.
- Added a joint deterministic MILP for maintenance task day/team assignments, spare-part purchase orders, supplier lead times, shared supplier daily capacity, integer inventory balances and end-of-day safety stock.
- Added strict CSV/JSON CLIs, 11 JSON Schemas, five CSV templates plus one JSON metadata template, synthetic end-to-end outputs and acceptance/test documentation.
- Scope limits: no raw-sensor normalization, learned RUL, causal maintenance-effect estimation, stochastic corrective-part demand, uncertain supplier lead times, inter-location spare transfers, technician routing, or platform-only profit objective.

## 0.21.0 — Preventive Maintenance Scheduling and Reliability-Aware Simulation

- Added a binary MILP that assigns one preventive-maintenance task per physical asset to a day and qualified maintenance team, under shared skill-pool technician-hour capacities.
- Added optional task deferral, mandatory task windows, minimum expected availability filters, discounted maintenance/repair/downtime costs, and an explicit analyst-supplied post-maintenance failure-rate multiplier.
- Generated deterministic, non-overlapping within-day task windows by sequentially packing selected tasks from each team's shift start; crew capacity is shared across equipment categories.
- Added a validated adapter from the optimizer plan to simulation maintenance windows. The event simulator reserves an idle asset during the planned window, records missed windows if the asset is rented or transferring, charges the declared cost bearer, and applies the post-maintenance failure-rate multiplier only after successful completion.
- Preserved Listing choice and physical-asset identity; maintenance never substitutes another Listing or asset for the customer.
- Added strict CSV/JSON scenario assembly, CLI planner, schedule export, 7 new JSON Schemas, data handoff, synthetic end-to-end demo and regression tests.
- Limitations are explicit: constant-rate Poisson failures, one preventive task per asset per horizon, day-level expected-exposure approximation, pooled team-hours rather than technician routing/parts inventory, and no automatic rescheduling when a planned window is missed.
- Synthetic examples validate software behavior only; maintenance-effectiveness multipliers, repair costs, exposure hours and opportunity costs require evidence or analyst assumptions.

## Repository setup

- Consolidated the existing 0.3.1 research kernel as the initial `MEPO` repository baseline.
- Added project mission, development workflow, repository structure, and ADR-0001.

## 0.3.1 — Initial repository baseline

- Inherited 0.1-G data-contract and mathematical-integrity kernel.
- Added deterministic multi-period inventory allocation model (0.2.0).
- Added deterministic multi-segment owned-asset portfolio economics model (0.3.1).
- Added audit, validation, sensitivity, and real-data collection documentation.

## 0.4.0 — Empirical Data Contracts & Baseline Estimation

- Added canonical Pydantic contracts and JSON Schemas for demand requests, rental episodes, listing exposures, daily availability, assets, supplier contracts, financial transactions, operational costs, logistics legs, purchase quotes, location zones, travel-time matrices, logistics capacity, rental extensions, service events, observation metadata and segment-month coverage.
- Added strict CSV ingestion with row-level validation errors and safe handling of blank optional/default fields.
- Added monthly descriptive demand-arrival rates with exact Poisson confidence intervals and explicit segment-month observed exposure days; zero-coverage months are reported as not observed rather than zero demand.
- Added Kaplan-Meier rental-duration estimates with right-censored active rentals and restricted mean duration.
- Added reproducible synthetic estimator data/demo and a real-data batch validation CLI.
- Added team-facing versioned data collection handoff, 16 CSV templates, JSON Schemas and observation-metadata template.
- Added explicit financial `transaction_role` semantics to distinguish cash movements from settlement allocations and accounting recognition entries.
- Required full segment-month coverage rows, including zero-request months, to prevent missing exports being read as zero demand.
- Added competing-event handling for lost/written-off rentals, common supported RMST horizons, and provenance consistency checks.
- Synthetic data remain software-validation fixtures, not market evidence.

## 0.5.0 — Customer Listing Choice Estimation

- Added explicit `decision_resolution` (`selected`, `no_purchase`, `pending`, `unknown`) and optional `request_id` to listing-exposure records. Choice-set validation requires a unique selected alternative for selected sets and no selected alternative for other resolutions.
- Added a pooled multinomial-logit estimator with an explicit no-purchase alternative; pending/unknown choice sets are excluded rather than misclassified.
- Added coefficients, odds ratios and model-based confidence intervals, fit statistics, predicted alternative probabilities, and observed/predicted owned, third-party and no-purchase shares overall and by category/location.
- Added synthetic exposure generation, an estimation demo, a reusable CSV CLI, five JSON Schemas and model acceptance tests.
- Documented the IIA, common-coefficient, non-causal, rank-endogeneity, selective-exposure and independent-choice-set limitations. Synthetic results remain software-validation fixtures, not market evidence.

## 0.6.0 — Supplier Offer Response and Fulfillment Reliability

- Added `SupplierOfferEventRecord` with explicit response-stage and fulfillment-stage outcomes, stable pseudonymous links, timezone-aware lifecycle timestamps and unit-count invariants.
- Added a descriptive estimator for response rate, acceptance conditional on response, accepted-offer rate, unit acceptance, response latency, full fulfillment, owner-attributable failures and unit fulfillment.
- Added exact Clopper–Pearson intervals, overall/owner/offer-context/category-location/owner-segment summaries, input/config hashes and explicit inference warnings.
- Excluded uncontacted owners, pending/unknown offers, platform withdrawals and pre-response customer cancellations from response denominators; excluded post-acceptance customer/platform cancellations from owner reliability.
- Added a supplier-offer CSV template, 4 JSON Schemas, versioned handoff documentation, reusable real-data CLI, deterministic 1,200-row synthetic fixture and 9 new tests.
- Updated estimation package/repository version to 0.6.0.
- Synthetic supplier rates remain software-validation outputs, not marketplace evidence; causal commission/incentive response and owner-clustered inference remain out of scope.

## 0.7.0 — Integrated Scenario-Based Sourcing and Owned-Fleet Optimization

- Added a two-stage stochastic MILP with common first-stage owned-fleet purchases and scenario-specific integer fulfilment recourse.
- Added joint demand / third-party net-capacity uncertainty states with explicit probabilities, cross-segment/day capacities, and strict coverage validation.
- Preserved listing-based choice: each demand cohort remains in its selected owned or third-party channel; no substitution is permitted.
- Added expected NPV, weighted CVaR of NPV shortfall, risk-adjusted objective, no-purchase baseline, state outcomes, cohort allocations, and scenario/day capacity balances.
- Added deterministic synthetic 21-day, three-state demonstration, 8 JSON Schemas, 5 input templates, team handoff, mathematical specification, acceptance criteria, and schema export script.
- Added independent enumeration, deterministic one-state equivalence, CVaR-risk, infeasibility, non-substitution, schema, and adversarial input tests.
- Scenario probabilities and joint-state dependence remain analyst-supplied; no automatic probabilistic calibration from 0.4–0.6 is claimed.
- Synthetic demonstration figures are software-validation outputs only, not market estimates or purchase recommendations.

## 0.8.0 — Distributionally Robust Sourcing and Service Chance Constraints

- Extended the integrated sourcing MILP with interval-simplex ambiguity over joint-state probabilities; the robust expected-NPV component is dualized exactly and solved in the same MILP.
- Added per-state probability lower/upper bounds, with paired-field validation and degenerate-interval compatibility with the 0.7 nominal stochastic model.
- Added an optional system-level chance constraint for aggregate fulfilment service; the implementation uses the conservative sum of state upper probability bounds over failure states and explicitly reports this conservatism.
- Kept CVaR under nominal probabilities and documented that the expected-NPV component, not CVaR, is distributionally robust in this release.
- Added a three-policy comparison: deterministic reference-state purchase policy evaluated across all states, nominal stochastic optimization, and interval-distributionally robust optimization.
- Added fixed-first-stage purchase evaluation, robust probability reconstruction, extra JSON Schema fields, CSV assembly support, synthetic demonstration, team handoff and acceptance criteria.
- Added independent enumeration, interval-simplex probability, robust chance-boundary, schema and fixed-policy tests. Synthetic output remains software-validation evidence only.


## 0.9.0 — Discrete-Event Operational Simulation

- Implemented a deterministic-seed event queue for stationary Poisson request arrivals, reduced-form fixed-Listing choice and an explicit no-purchase option.
- Added separate events for customer cancellation, supplier response/no-response, acceptance/rejection, post-acceptance fulfilment failure, delivery attempt, rental return and active-rental censoring.
- Added listing-level finite asset pools with capacity-zero support, rental lognormal duration, optional extension, cleaning and probabilistic maintenance downtime.
- Preserved the selected Listing ID and ownership channel throughout; unavailable listings are not replaced with another Listing.
- Added end-of-horizon accounting for unresolved selected requests, accepted suppliers pending delivery and active/censored rentals so they are not misclassified as failures.
- Added common-random-number policy comparisons using stable segment arrival streams and request-specific random marks.
- Added per-replication KPIs, empirical quantiles, per-Listing utilization/contribution, input SHA-256, event trace (one replication only), JSON CLI, synthetic three-policy demo and simulation JSON Schemas.
- Added analyst-facing simulation parameter templates and calibration guidance linking 0.4 demand, 0.5 choice, 0.6 supplier, duration, and asset-service evidence.
- Documented limitations: stationary Poisson arrivals, listing-level pools, lognormal rental duration assumption, exogenous delivery delays, no live systems, and no purchase-capex/working-capital/tax/refund model.
- All demo inputs and outputs are synthetic software-validation fixtures, not observed market evidence or operating recommendations.


## 0.10.0 — Shared Physical Assets and Time-Varying Demand

- Added explicit physical asset identifiers on Listings; a physical unit may be referenced by multiple Listings only when channel, owner and service segment remain consistent.
- Replaced duplicated per-Listing resource pools with a shared physical-asset availability calendar, preventing one device from being rented simultaneously through multiple Listings.
- Added owner-wide concurrent capacity ceilings across all third-party Listings, with separate physical-asset-pool and owner-shared-capacity failure counters.
- Added non-homogeneous Poisson arrivals with normalized 24-hour and 7-day multiplier profiles and an explicit calendar start weekday.
- Added per-physical-asset utilization/delivery reports, explicit provided-versus-synthetic ID provenance, unique-asset utilization, owner shared-capacity utilization, and hourly/weekday arrival-profile summaries. Short horizons now include exact weekday occurrence counts so an unobserved weekday is not misread as zero demand.
- Extended policy comparison validation to require identical temporal arrival profiles and calendar anchors when common random numbers are enabled.
- Extended CSV assembly to preserve JSON-encoded physical asset IDs, owner shared-capacity inputs, simulation CLI outputs (including temporal observation counts), JSON Schemas, calibration guidance and adversarial tests.
- All time profiles, asset IDs and owner capacity limits in the synthetic demo are illustrative software fixtures, not observed market calibration.


## 0.11.0 — Empirical Simulation Calibration

- Added explicit hourly source-coverage contracts and a timezone-aware multiplicative Poisson calibration for hourly and weekday demand effects, including disconnected-design checks, zero-demand handling, neutral-prior shrinkage and convergence diagnostics.
- Connected existing right-censored Kaplan–Meier rental-duration estimates to individual Listings by equipment category, static service zone and ownership channel.
- Added event-mass inverse sampling for empirical KM curves; residual survival mass is held unresolved through the simulation horizon without tail extrapolation. Prevented double-counting observed rental extensions.
- Added provenance-aware calibration bundles and a CLI that builds profiles from de-identified request, coverage and rental-episode CSVs, records source SHA-256 fingerprints and row counts, and optionally applies them to a simulation config.
- Extended simulation segments with category, fixed service-zone, IANA timezone and explicit simulation-date anchors; extended templates, ingestion, schemas and CSV round-trip tests.
- Added versioned hourly coverage notes, team handoff, mathematical specification, acceptance criteria and synthetic integration fixtures.
- Documented that temporal shape is not identified for zero-request groups, KM assumes non-informative censoring, competing terminal events are excluded, and cross-zone transfers, travel, DST simulation, seasonal and burst effects remain outside scope.
- Synthetic calibration and simulation outputs are software-validation fixtures, not observed market evidence.


## 0.12.0 — Geographic Asset Rebalancing

- Added a time-expanded, multi-zone, multi-period integer MILP for aggregate asset rebalancing in one explicitly declared equipment category per solve. Travel times are rounded up to whole periods; lane-period capacities, inventory conservation, unmet demand and holding costs are represented explicitly.
- Added explicit historical `AssetTransferEventRecord` contracts and a CSV template for actual planned/completed/failed/cancelled asset movement records, including optional equipment category, timezone-aware actual departure/arrival and auditable cost references.
- Added descriptive transfer-lane calibration by equipment category and directed origin-destination pair, reporting completion/status counts and observed travel-time, distance and actual-cost quantiles with low-sample warnings and source SHA-256 provenance.
- Extended the event simulator with directed transfer lanes, explicit initial locations for multi-zone physical assets, pre-scheduled asset transfers, in-transit unavailability, arrival events, lane daily limits, transfer costs and zone-specific capacity failures.
- Kept physical asset IDs, owner-wide shared capacity, fixed Listing choice and no-substitution rules intact across transfers. Owner-borne transfer costs are rejected for platform-owned assets.
- Added event-simulation CSV assembly for transfer lanes, initial asset locations and scheduled movements, plus a two-zone single-physical-asset synthetic demonstration.
- Added a three-zone aggregate rebalancing example, independent brute-force oracle tests, transfer lifecycle tests, historical transfer CSV round-trip tests, 7 rebalancing JSON Schemas and acceptance/team handoff documentation.
- The aggregate MILP and physical-asset simulator are not automatically coupled: the MILP produces aggregate unit moves; a separate feasibility adapter is still needed to assign those moves to specific asset IDs. No vehicle routing, live dispatch, congestion or stochastic transfer failure is claimed.
- Synthetic examples are software-validation fixtures, not observed demand, logistics cost, travel time or business recommendations.


## 0.13.0 — Asset-Level Transfer Planning and Vehicle Routing

- Added an adapter from fixed 0.12 aggregate zone-period transfer decisions to unique physical asset IDs, requiring exact inventory reconciliation, explicit owner authorization and pickup availability windows.
- Added paired pickup/delivery route tasks using the existing homogeneous-fleet VRPTW solver, with vehicle capacity, shift, same-vehicle pairing and lane minimum travel time enforced.
- Added optional complete static directed road-time/distance matrix support to the route solver; Euclidean distance remains an explicitly labelled approximation when the matrix is absent.
- Added a direct `simulation_schedule` projection with separate pickup lock, vehicle departure and service-complete arrival timestamps. The event simulator reserves the device from pickup-service start, blocks new rentals during loading, marks it in transit after departure, and releases it after destination unloading.
- Added strict CSV assembly, source hash provenance, 7 new vehicle-routing JSON Schemas plus the updated scheduled-transfer Schema, analyst templates, versioned handoff documents and a synthetic two-zone demonstration.
- Kept aggregate lane transfer costs and vehicle route costs separate to avoid accidental double-counting.
- Explicitly bounded the adapter to one category, 24-hour planning periods, a homogeneous fleet, one daily route batch per vehicle, and at most nine physical transfers per batch; larger batches remain explicitly unrouted.
- Added regression tests for physical asset selection, inventory reconciliation, authorization, availability, directed travel matrices, route timing, cross-period asset state, pickup reservation, schedule projection and CSV ingestion. All toy data are synthetic software-validation fixtures, not real travel, cost or business evidence.


## 0.14.0 — Integrated Multi-Period Operations Optimization

- Added a bounded joint MILP that chooses discrete owned-asset purchases, physical-asset rental starts, asset inventory flows between zones, feasible vehicle route columns and unmet demand within one multi-period formulation.
- Added exact small-instance single-vehicle VRPTW route-column generation for every candidate movement subset up to the configured per-route move limit; uncertified or time-limited route subproblems abort rather than silently shrinking the candidate universe.
- Added a shared wall-clock time budget for complete route-column generation plus the integrated master MILP.
- Scoped optimality metadata to the complete generated route-column universe and disclosed non-zero MIP gaps without claiming an exact optimum.
- Added an analyst CSV assembler for physical assets, zones, directed lanes, period demand, homogeneous fleet, directed travel arcs, owner transfer capacities and scenario metadata, including source SHA-256 fingerprints.
- Added `initial_occupied_until_period` to represent existing rentals crossing the planning-horizon boundary; busy assets remain in the physical registry but cannot serve new demand or move before their first-free period.
- Added a mandatory per-asset `platform_net_contribution_per_rental_toman` input to distinguish owned-asset rental receipts/direct variable cost from third-party retained commission/direct platform cost. The objective credits fulfilled-rental contribution separately from purchase and logistics costs and allows a negative net objective value. Terminal balances preserve rental occupation extending beyond the horizon.
- Added simulation-schedule projection compatible with `ScheduledAssetTransfer`, objective cost reconciliation, purchase decisions, asset moves, demand outcomes and period asset balances.
- Added analyst handoff, mathematical specification, acceptance criteria, 12 JSON Schemas, synthetic two-zone purchase-versus-transfer fixture and independent small-instance enumeration checks.
- Kept the model bounded to one category, up to seven daily periods, one depot, homogeneous fleet, static travel, no same-period transfer service, deterministic whole-period rental duration and at most eight authorized asset×lane movement options.
- Synthetic examples are software-validation fixtures only, not market observations or buying recommendations.

## [0.15.0] — Heterogeneous fleet in integrated operations

- Replaced the homogeneous-fleet restriction in the integrated operations model with vehicle-specific route columns.
- Route feasibility and cost now use each vehicle's own load capacity, shift window, activation cost, distance cost and driver-hour cost.
- The master MILP limits each vehicle to at most one selected route per planning period and can select different vehicle types in the same period.
- Preserved one-category-per-run, common-depot, static travel, bounded route-column and one-route-per-vehicle-period limitations.


## [0.16.0] — Multi-category shared-fleet integrated optimization

- Extended the integrated operations MILP from one equipment category per solve to multiple categories with category-specific demand and category-by-zone initial inventory reconciliation.
- Preserved unique physical asset identity and immutable equipment category; assets can only serve same-category demand, preventing silent cross-category substitution.
- Shared vehicle-period route selection across all categories in one master MILP; each selected route consumes the same vehicle's single-period route allowance.
- Added explicit vehicle category compatibility through `supported_equipment_categories`.
- Added normalized load-unit, optional kg and m³ payload capacities to the paired-pickup/delivery route DP, with cumulative feasibility checked after every stop.
- Added strict CSV support for category-tagged demand, category-specific opening inventory and JSON-encoded vehicle compatibility. Preserved legacy single-category inputs and historical CSV projection compatibility.
- Added multi-category synthetic fixture, route-load reports, 12 refreshed JSON Schemas, team handoff, mathematical specification, acceptance criteria and regression tests for shared fleet, category compatibility, inventory reconciliation, payload dimensions and legacy compatibility.
- Scope remains bounded to at most seven 24-hour periods, one depot, static travel, at most one route per vehicle-period, bounded route subsets and deterministic whole-period service. No 3D packing, driver scheduling, live dispatch or market-calibrated claims are made.
- Synthetic outputs are software-validation fixtures only, not observed demand, fleet capability, market estimates or purchase recommendations.


## [0.17.0] — Multi-trip shared-fleet scheduling

- Extended integrated vehicle-period route decisions to ordered daily schedule columns containing up to three sequential depot-to-depot trips.
- Re-solved every subsequent trip at its actual departure time after the previous return, explicit per-vehicle depot turnaround and a separate driver-rest interval; no route is shifted forward from a stale time-window solution.
- Added per-vehicle `depot_turnaround_min` and `driver_rest_between_trips_min`, plus bounded controls for maximum trips and complete schedule-column enumeration. A schedule-universe cap breach rejects the scenario rather than returning an optimum over a partial universe.
- Charged vehicle activation once per vehicle-day, distance cost over all trips, and driver cost over the paid span from first shift departure to final depot return.
- Added trip-level summaries, trip IDs in route stops and asset-move outputs, simulator-schedule trip provenance and a dedicated vehicle-trip CSV audit.
- Updated strict fleet CSV ingestion and templates while retaining the 0.16 legacy fleet CSV header with documented default turnaround/rest values.
- Added a synthetic two-category/two-trip scenario and regression tests for sequential timing, rest/turnaround, shift-end feasibility, one-time activation cost, schedule caps, schema validation and legacy CSV compatibility.
- Scope remains deterministic: a fixed 24-hour planning period, one common depot, static directed travel, one daily schedule per vehicle, no continuous-driving break calendar, no dynamic congestion, no stochastic travel or live dispatch.
- Synthetic outputs are software-validation fixtures only, not observed vehicle, road, cost or business evidence.


## [0.18.0] — Asset lifecycle economics

- Added explicit discounted lifecycle valuation for platform-owned assets: acquisition, installation/commissioning, useful life, residual value, annual discount rate, planned maintenance, expected repair, insurance, downtime opportunity cost and end-of-life disposal.
- Added full-life lifecycle NPV, equivalent monthly/daily ownership cost, separate straight-line management depreciation and stable calculation fingerprints.
- Added optional `asset_lifecycle_profiles.csv` ingestion and lifecycle mode in the integrated purchase/operations MILP. Candidate acquisition plus installation is enforced by the capital budget; equivalent daily ownership cost is allocated over remaining 24-hour planning periods.
- Kept actual capex separate from the operational objective and depreciation outside the objective to avoid double counting. Legacy capex mode remains unchanged when no lifecycle profile file is provided.
- Added standalone lifecycle valuation CLI, integrated report outputs, JSON Schemas, synthetic example, team handoff and acceptance criteria.
- Existing owned-asset profiles are valuation-only; repair/downtime expected values remain analyst inputs, not estimated event distributions.


## [0.19.0] — Empirical asset reliability and maintenance decision analysis

- Added a repairable-asset reliability estimator using asset registry exposure and asset-service-event history.
- Preferred first-listed timestamp as the operating exposure start, with a warned acquisition-date fallback; retired assets require a retirement date.
- Counted repair starts inside the observation window as failure proxies, unioned overlapping non-cancelled service downtime, and right-censored ongoing/cutoff-crossing repairs.
- Added per-asset and pooled category/model/channel failure rates, exact Garwood Poisson confidence intervals, MTBF, completed-repair MTTR summaries and historical availability. Zero-failure assets retain a positive upper confidence bound and report MTBF as null.
- Added an explicit continue/repair/replace discounted-cost comparison with action costs, month-one planned downtime, expected repair cost/downtime, horizon-end disposal and residual values, plus an optional expected-availability floor.
- Added a helper to build the continue baseline from an empirical reliability estimate using either the point rate or the upper confidence bound; missing MTTR requires an explicit analyst override.
- Post-repair and replacement reliability are analyst-supplied scenario assumptions; the model does not infer causal repair effectiveness from observational before/after data.
- Added reliability estimation and maintenance decision CLIs, a synthetic end-to-end demo, 9 JSON Schemas, templates, versioned handoff and acceptance documentation.
- The reliability layer is not yet connected to stochastic in-rental interruptions in the event simulator or to physical asset availability constraints in the integrated operations MILP.
- Synthetic outputs are software-validation fixtures only, not measured asset reliability, maintenance recommendations or procurement evidence.


## [0.20.0] — Reliability-aware operational simulation

- Added asset-specific in-rental failure and corrective-repair policies to the event-driven simulator, with explicit channel/owner/provenance matching and recurrent failures after repair.
- Added exponential time-to-failure sampling per 1,000 active rental operating hours using keyed random streams that do not alter arrival, choice, rental-duration or supplier streams.
- Added response delay, repair duration, post-repair check, service-interruption and repair-cost attribution for platform and third-party owners.
- Kept the selected customer Listing/physical asset fixed during failure; no silent substitution, refunds or compensation are assumed. Repairs that outlast rental return extend asset and third-party owner-capacity unavailability.
- Added an adapter from 0.19 per-asset reliability estimates to 0.20 simulator policies, defaulting to the upper Poisson confidence bound and requiring explicit repair cost/bearer/owner inputs and MTTR override when needed. Mixed provenance is not labelled fully observed.
- Added JSON and CSV reliability-policy ingestion to the simulation assembler, a typed analyst-economics input contract, JSON Schemas, templates, team handoff and a synthetic paired-baseline/event-trace demonstration.
- Added tests for recurrent failures, repair-in-progress horizon censoring, cost-bearer separation, post-return capacity blocks, determinism, legacy no-policy behavior, estimator CSV/JSON integration and schema round trips.
- Synthetic examples remain software-validation fixtures only; the constant hazard, no-idle-failure, repair response/duration and cost assumptions do not establish real equipment reliability or operating economics.
