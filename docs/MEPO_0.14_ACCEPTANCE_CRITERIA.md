# MEPO 0.14.0 — Acceptance Criteria

A release candidate is accepted only when all relevant criteria pass.

## Contracts and input integrity

- [ ] One run contains exactly one equipment category.
- [ ] Planning horizon is 1–7 whole 24-hour periods.
- [ ] Physical `asset_id`, zone, lane and vehicle identifiers are unique.
- [ ] Existing physical asset counts reconcile exactly to opening inventory by zone; purchase candidates are excluded.
- [ ] Purchase candidates are platform-owned, have positive purchase cost and are activated only from their declared period.
- [ ] Existing assets with an in-progress rental at the horizon boundary declare a first-free period; they cannot be used or moved earlier.
- [ ] Every existing asset and purchase candidate supplies an explicit platform net contribution per fulfilled rental; no missing value is silently imputed as zero.
- [ ] Purchase candidates cannot carry an initial in-progress rental; `initial_occupied_until_period` is bounded by horizon + 1.
- [ ] Third-party assets have owner IDs; transfer requires explicit authorization.
- [ ] Demand contains exactly one row for every zone × period, including true zero-demand periods.
- [ ] Fleet is homogeneous and shift duration is positive.
- [ ] Directed travel matrix, when supplied, has all non-self arcs for depot and all zones.
- [ ] CSV headers are exact; duplicate directed arcs/owner capacity rows and invalid Boolean strings are rejected.
- [ ] Input source hashes are recorded.

## Integrated MILP correctness

- [ ] Existing and purchased assets have valid location-state activation.
- [ ] Asset flow conserves each physical device across every period.
- [ ] An asset can move at most once per period and must occupy the origin at period opening.
- [ ] An asset cannot be moved while an existing rental occupies it.
- [ ] Rental starts require opening-period presence, respect initial in-progress occupancy, and obey deterministic whole-period occupancy.
- [ ] Terminal asset balances report rentals that remain active beyond the planning horizon as occupied.
- [ ] Demand served plus unmet demand equals declared demand exactly.
- [ ] Capital budget, lane-period and optional owner-period caps are enforced.
- [ ] Each route column consumes one vehicle; selected columns per period do not exceed fleet size.
- [ ] Same physical asset cannot be counted twice through multiple Listings.
- [ ] Route columns use feasible pickup/delivery pairs, vehicle load flow, shift windows and lane minimum travel time.
- [ ] Period-t transfers enter destination inventory at period t+1; they cannot serve period-t demand.
- [ ] Objective reconciles to purchase cost + vehicle route cost + non-vehicle transfer cost + incremental unmet penalty − platform service net contribution.
- [ ] Objective value is allowed to be negative and is not labelled statutory profit or NPV.

## Solver and optimality reporting

- [ ] Candidate route subsets are solved exactly or rejected; time-limited/incomplete route subsets are not silently omitted.
- [ ] `time_limit_seconds` is a shared wall-clock budget covering route-column generation and master MILP.
- [ ] If the route universe cannot be completely generated within budget, the solver raises a timeout instead of reporting an optimum over incomplete columns.
- [ ] If the returned MIP gap is positive, metadata does not claim an exact mathematical optimum.
- [ ] Any global-optimality statement is explicitly scoped to the complete generated route-column universe and the declared assumptions.
- [ ] An independent small-instance oracle agrees with the integrated objective.

## Output and reproducibility

- [ ] Simulation schedule rows validate against `ScheduledAssetTransfer`.
- [ ] JSON output validates against published schemas.
- [ ] CSV outputs use stable headers and LF line endings.
- [ ] Scenario, input hashes, solver version, termination status and limitations are reported.
- [ ] Synthetic outputs are labelled synthetic and are not represented as market evidence.
- [ ] Editable install, compileall, both pytest launchers, CLI smoke tests, schema export and `git diff --check` pass.
- [ ] Git working tree is clean after commit; the source ZIP and Git Bundle are independently verified.
