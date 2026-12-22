# MEPO 0.23 — Data, Schema and Analyst Template Pack

This pack preserves MEPO data contracts through 0.23 and adds stochastic spare-parts scenario templates and schemas.

## Included content

## Version 0.23 inventory

- 61 CSV templates and 12 JSON input/metadata templates across the repository's data-template catalogue.
- 134 JSON Schemas across estimation, simulation, routing, integrated operations, economics, condition assessment and stochastic spare recourse.
- Versioned technical, team handoff, acceptance and test documents through MEPO 0.23.
- Synthetic examples and reproducible outputs for estimation, integrated operations, reliability, preventive maintenance, condition assessment, deterministic spare-aware planning and stochastic spare recourse.


- `data/templates/` — current templates across estimation, portfolio, sourcing, rebalancing, simulation, vehicle routing and integrated operations.
- `schemas/` — published JSON Schemas, including the updated integrated plan/route/trip schemas and simulator scheduled-transfer schema.
- `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md` — foundational collection rules and privacy constraints.
- `docs/MEPO_0.11_EMPIRICAL_SIMULATION_CALIBRATION.md` — empirical arrivals and rental-duration calibration.
- `docs/MEPO_0.12_GEOGRAPHIC_REBALANCING.md` — aggregate geographic rebalancing.
- `docs/MEPO_0.13_ASSET_LEVEL_VEHICLE_ROUTING.md` — physical-asset selection and vehicle routing.
- `docs/MEPO_0.14_INTEGRATED_MULTI_PERIOD_OPERATIONS.md` — integrated purchase, service, inventory and route optimization.
- `docs/MEPO_0.16_MULTICATEGORY_SHARED_FLEET.md` — shared-fleet competition across equipment categories.
- `docs/MEPO_0.17_MULTI_TRIP_FLEET_SCHEDULING.md` — sequential vehicle-day trip scheduling, turnaround, rest and cost accounting.
- `docs/MEPO_0.17_TEAM_DATA_HANDOFF_FA.md` — Persian vehicle-data/analyst handoff.
- `docs/MEPO_0.17_ACCEPTANCE_CRITERIA.md` — version 0.17 acceptance checks.
- `docs/MEPO_0.18_ASSET_LIFECYCLE_ECONOMICS.md` — discounted lifecycle cash-flow valuation and integration into purchase decisions.
- `docs/MEPO_0.18_TEAM_DATA_HANDOFF_FA.md` — Persian lifecycle data guidance.
- `docs/MEPO_0.18_ACCEPTANCE_CRITERIA.md` — lifecycle valuation and integrated MILP acceptance checks.
- `data/synthetic/integrated/` — labelled synthetic integrated and multi-trip examples only.

## Important distinction

Raw operational history (requests, rentals, asset identity, owner offers, transfers, finance and cost events) should be recorded from actual source systems and de-identified before entering MEPO. Files under `integrated_operations/` are analyst-prepared scenario inputs, not operational data-entry forms. Purchase candidates, demand by period, lane costs, road matrices, fleet economics, unmet-demand penalties and `platform_net_contribution_per_rental_toman` must be evidence-backed or explicitly labelled synthetic/assumed.

Optional `asset_lifecycle_profiles.csv` activates lifecycle-cost mode. It must contain explicit documented inputs; when present, every purchase candidate requires a matching profile. Acquisition plus installation remains in the capital-budget constraint, while the operational objective uses equivalent daily ownership cost. The full-life NPV and straight-line management depreciation are reported separately; depreciation is not double-counted in the objective. If lifecycle profiles are used, rental contribution must exclude the same maintenance/repair/insurance/downtime costs.

Vehicle schedule inputs are per actual vehicle. In 0.17, `depot_turnaround_min` and `driver_rest_between_trips_min` are separate, sequential intervals between trips. Current fleet templates include both fields. The exact legacy 0.16 fleet header is still accepted with the documented compatibility defaults (30-minute turnaround and zero rest); multi-trip observed-data work should use the current template and evidence-backed values.

`max_trips_per_vehicle_period` controls the maximum number of trips in one vehicle-day schedule. `max_trip_schedule_columns_per_vehicle_period` caps the complete generated daily-schedule universe. If the cap is exceeded, the model rejects the scenario rather than solving a truncated candidate universe and claiming optimality.

Do not put names, phone numbers, national IDs, medical records, precise home addresses, bank credentials or other direct identifiers in this research pack.

`MANIFEST.sha256` contains SHA-256 fingerprints for packed files. It excludes itself.


## MEPO 0.20 — Reliability-aware simulation

This pack adds the analyst-prepared `asset_reliability_policies_template.csv` and `reliability_policy_economics_template.json`, plus `asset_reliability_policy.schema.json` and `reliability_policy_economics_input.schema.json`. The raw operational history remains in the existing asset registry and service-event tables. Do not treat the policy templates as observed failure records.

The 0.19-to-0.20 adapter uses the upper Poisson confidence bound by default and requires explicit repair costs, cost bearers and third-party owner mapping. Response delay and post-repair checks are analyst assumptions unless backed by source data. The simulator does not model idle failures, ageing, customer compensation, replacement units or repair crew/spare-part constraints.

## MEPO 0.21 — Preventive Maintenance

The `data/templates/preventive_maintenance/` folder contains analyst-prepared planning metadata, task and technician-team templates, and the simulator schedule format. It is not a mandatory operations form. Actual maintenance and repair episodes continue to be recorded in the existing `asset_service_events` and cost-event tables. The post-maintenance failure-rate multiplier is an explicit evidence-backed or analyst-supplied assumption; it is not inferred by the 0.19 reliability estimator.

## MEPO 0.22 — Condition-Based Assessment and Spare-Aware Maintenance

This update adds five CSV templates and one JSON metadata template:

- `data/templates/condition_based/condition_observations_template.csv` — one already-normalized condition observation per asset/time; 0=healthy and 1=critical.
- `data/templates/condition_based/condition_policies_template.csv` — analyst-owned warning/maintenance/critical thresholds, freshness and hazard-multiplier calibration.
- `data/templates/condition_based/condition_metadata_template.json` — example `as_of` and provenance metadata.
- `data/templates/spare_parts/maintenance_part_requirements_template.csv` — required part quantity per task/part/location.
- `data/templates/spare_parts/spare_part_inventory_template.csv` — opening stock, safety stock and holding cost per part/location.
- `data/templates/spare_parts/spare_part_supplier_options_template.csv` — deterministic lead time, delivered unit cost, fixed order cost, MOQ, max order and shared supplier daily capacity.

It also adds 11 JSON Schemas under `schemas/economics/`, condition/spare CLIs, a synthetic end-to-end example and five technical/handoff/acceptance/test/data-index documents.

The condition score is normalized outside MEPO. Its mapping to failure-rate multipliers is an analyst calibration assumption, not a learned or causal estimate. Missing/stale condition evidence remains unknown. The spare-aware MILP jointly schedules maintenance tasks, supplier orders and inventory flows; receipts occur at start of arrival day and maintenance consumes parts on the selected day. Daily supplier capacity is shared across part/location options. It does not model stochastic corrective-part demand, uncertain supplier delivery, inter-location spare transfers, technician travel or platform-only profit optimization.

Run the synthetic example:

```bash
python -m examples.economics.run_condition_and_spares_demo
```

All demo measurements, hazard parameters, supplier quotes, lead times and stock quantities are synthetic fixtures, not operating evidence.


## MEPO 0.23 — Two-stage stochastic spare-parts recourse

The new `data/templates/stochastic_spares/` folder contains: scenario probability rows, scenario-specific corrective spare demand, regular supplier delivery shocks, emergency supplier options, and a complete JSON planning scenario template. Reuse the 0.22 spare inventory, regular supplier, maintenance part-requirement and fixed preventive-maintenance plan contracts.

Regular supplier orders are first-stage and common across all scenarios. Scenario-specific emergency orders and shortage/inventory outcomes are recourse. Missing delivery shocks mean nominal on-time delivery. A failed regular order remains paid and produces no receipt. Emergency suppliers are assumed dependable; no inter-depot spare transfers or scenario-specific maintenance rescheduling are included. The model assumes the complete scenario is revealed before recourse and is not a multistage non-anticipative policy.

Run `python -m examples.economics.run_stochastic_spares_demo` for a clearly synthetic fixture. For an analyst JSON scenario use `python -m examples.economics.run_stochastic_spare_planner --scenario path/to/scenario.json --output-dir outputs/stochastic_spares`. See `docs/MEPO_0.23_STOCHASTIC_SPARE_RECOURSE.md` and `docs/MEPO_0.23_TEAM_DATA_HANDOFF_FA.md`.


New 0.23 scenario templates are in `data/templates/stochastic_spares/`: uncertainty scenarios, corrective spare demand, regular supplier delivery shocks, emergency supplier options and a complete JSON scenario skeleton. Reuse the 0.22 inventory, regular supplier and maintenance part-requirement templates. First-stage regular purchase decisions are common across scenarios; emergency orders and shortage outcomes are scenario-specific. The two-stage perfect-information assumptions and limitations are documented in `docs/MEPO_0.23_STOCHASTIC_SPARE_RECOURSE.md`.

## MEPO 0.24 — Multistage stochastic spare-parts planning

This update adds four CSV analyst/review templates under `data/templates/multistage_spares/`: information nodes, node-level corrective demands, node-level supplier delivery shocks, and open purchase orders carried from a previous planning horizon. It also adds one complete JSON scenario template, nine JSON Schemas, a CLI, synthetic branch-specific demo outputs, and versioned technical, Persian handoff, acceptance, test and data-index documents. The complete catalogue now contains **65 CSV templates, 13 JSON templates and 143 JSON Schemas**.

The JSON scenario is the executable input. The four CSV templates support scenario design and audit; a CSV-to-tree assembler is not yet provided. Each tree node describes information known at the start of that day. Decisions are represented once per information node and inherited by descendants, enforcing non-anticipativity. Supplier delivery shocks are revealed on the nominal arrival day.

For daily replanning, include previously committed orders in `initial_open_orders`. Pending regular orders remain exposed to a shock at their nominal receipt node; known delayed orders carry the revised expected-arrival date; failed orders produce no receipt. Their historical purchase cost is sunk and is not charged again. Reconcile already received orders into current on-hand stock instead of leaving them open. `open_orders_carried_forward.csv` and node inventory pipeline projections support the reconciliation.

The model is a finite analyst-authored tree, not a live purchasing system. Probabilities and events are not learned automatically; emergency suppliers are assumed dependable; maintenance timing is fixed; and there is no inter-location part transfer or ERP execution. See `docs/MEPO_0.24_MULTISTAGE_STOCHASTIC_SPARES.md`, `docs/MEPO_0.24_TEAM_DATA_HANDOFF_FA.md`, and `docs/MEPO_0.24_TEST_RESULTS.md`. All released 0.24 examples remain synthetic software-validation fixtures.


## Ownership and development

**Pack maintainer:** `ThinkOutSideTheBlock`. AI-assisted tools supported parts of implementation, documentation, testing, and repository recovery; the maintainer is responsible for review and release decisions.
