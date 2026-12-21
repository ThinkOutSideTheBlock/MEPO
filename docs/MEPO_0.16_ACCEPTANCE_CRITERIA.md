# MEPO 0.16 — Acceptance Criteria

- [x] A single run contains at least two equipment categories and category-specific demand rows.
- [x] Demand coverage is complete for every category × zone × period, including zero-demand cells.
- [x] Every physical asset has exactly one category; duplicate asset IDs remain rejected.
- [x] Initial inventory reconciles by category × zone to the unique existing physical asset registry.
- [x] Legacy single-category scenario payloads still validate without explicit category fields.
- [x] Every demand outcome identifies its equipment category.
- [x] An asset can only fulfil demand for its own category; no cross-category substitution occurs.
- [x] A selected vehicle route can contain assets from multiple categories when compatibility permits.
- [x] Selected route columns compete for one shared vehicle-period limit across all categories.
- [x] Vehicle support lists reject undeclared equipment categories and exclude incompatible route columns.
- [x] Common normalized load units are checked across the full route stop sequence.
- [x] Optional maximum payload weight and volume are checked after every stop.
- [x] If any vehicle declares a weight/volume ceiling, all vehicles and transferable assets declare the corresponding dimension.
- [x] The vehicle must return to the depot with zero load.
- [x] Owner transfer limits and lane-period capacities remain shared across categories.
- [x] Purchase budget, asset flow, opening-period service and rental occupancy remain conserved.
- [x] Strict CSV ingestion round-trips multiple categories, per-category inventory and vehicle compatibility JSON.
- [x] Generated JSON Schemas validate both single-category compatibility output and multi-category plan output.
- [x] The multi-category synthetic example solves and reconciles objective, transfers and category demand.
- [x] Synthetic reports are labelled synthetic and do not claim market evidence or purchase recommendations.
- [x] Full tests, compileall, editable install, CLIs, schema export, `git diff --check` and artifact verification pass.

## Scope of optimality

The integrated MILP is optimal only over the complete generated route-column universe and declared deterministic assumptions. The per-column route subproblem is the exact small-instance VRPTW solver under its static travel and paired pickup/delivery conventions. This is not a general proof of optimality for unrestricted VRP or a live dispatch schedule.
