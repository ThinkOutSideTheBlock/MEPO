# MEPO 0.13.0 — Acceptance Criteria

A release candidate is accepted only if all items below pass.

## Data and identity

- [ ] Exactly one registry row per physical `asset_id`.
- [ ] Asset IDs and vehicle IDs are unique.
- [ ] Physical asset counts reconcile exactly to aggregate initial inventory by zone.
- [ ] Every asset belongs to the single equipment category in the scenario.
- [ ] Third-party assets have an owner ID and explicit transfer authorization.
- [ ] Owned assets have no third-party owner ID and internal transfer authorization.
- [ ] Availability and pickup windows overlap the vehicle shift and pickup service.
- [ ] Boolean, NaN and infinite coordinates/numeric values are rejected.

## Aggregate-plan and lane consistency

- [ ] Aggregate plan status is `optimal` or `feasible_limit`.
- [ ] Every aggregate lane ID and origin/destination pair matches the route lane.
- [ ] Lane-period unit limits are not exceeded.
- [ ] Duplicate lane-period decisions are rejected.
- [ ] One equipment category and 24-hour periods are enforced.

## Vehicle route feasibility

- [ ] Fleet is homogeneous and vehicle IDs are unique.
- [ ] Directed travel matrix, when supplied, includes every directed depot/zone arc.
- [ ] Paired pickup and delivery use the same vehicle.
- [ ] Vehicle capacity and shift time windows remain feasible at every stop.
- [ ] Delivery service start is no earlier than pickup service completion plus lane minimum travel time.
- [ ] More than nine physical moves in one daily batch are explicitly unrouted under the current 18-task exact solver limit.
- [ ] Deterministic greedy asset selection and its lack of subset backtracking are disclosed; `infeasible` is not misrepresented as global infeasibility across all eligible asset combinations.
- [ ] An asset changes zone only after its full route batch succeeds.
- [ ] A failed first-period move cannot change the asset origin used in later periods.

## Event-simulator connection

- [ ] Schedule projection contains exact `ScheduledAssetTransfer` fields.
- [ ] `asset_lock_time_hours <= departure_time_hours < planned_arrival_time_hours` when all timestamps are supplied.
- [ ] Asset is blocked from new rentals at pickup-service start.
- [ ] Actual vehicle departure occurs after pickup service.
- [ ] Asset is in transit after departure and is released only after service-complete arrival.
- [ ] Planned arrival is not earlier than departure plus the lane minimum travel time.
- [ ] CSV ingestion round-trips the pickup lock, departure and planned arrival timestamps.

## Reproducibility and interpretation

- [ ] Scenario and input-source hashes are included in run metadata.
- [ ] Lane and vehicle costs remain separately reported to avoid double counting.
- [ ] The output reports the exact optimality scope and explicit solver limitations.
- [ ] Synthetic demo outputs are labelled synthetic and are not represented as market evidence.
- [ ] All tests, schema validation, CLI smoke tests and Git cleanliness checks pass.
