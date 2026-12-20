# MEPO 0.12.0 — Acceptance Criteria

## Physical-asset simulation

- [ ] One physical asset referenced by Listings in multiple zones is counted once systemwide.
- [ ] Multi-zone physical assets require exactly one explicit initial location.
- [ ] A scheduled transfer requires a known directed lane and a departure before the horizon.
- [ ] A transfer cannot start unless the asset is at the lane origin and is not rented/occupied.
- [ ] During transit the asset is unavailable in every zone.
- [ ] The asset becomes available in the destination only at arrival.
- [ ] A later transfer cannot overlap an earlier transfer or depart before arrival.
- [ ] Lane daily capacity is enforced over the schedule.
- [ ] Owner-borne transfer cost is rejected for platform-owned assets.
- [ ] Customer-selected Listing is never substituted after a transfer or stockout.
- [ ] Transfer cost bearer and platform contribution reconcile.

## Aggregate geographic-rebalancing MILP

- [ ] Each solve names exactly one equipment category.
- [ ] Every zone-period has an explicit demand row, including confirmed zeros.
- [ ] Travel hours are rounded up to integer periods, minimum one.
- [ ] Departures in period `t` cannot serve demand in `t`.
- [ ] Arrivals at the beginning of a period can serve demand in that period.
- [ ] Inventory is conserved across initial stock, served demand, transfers, and final stock.
- [ ] Lane-period transfer limits and integer unit decisions are respected.
- [ ] Units arriving beyond the horizon are reported in transit.
- [ ] Objective equals transfer cost + unmet penalty + holding cost.
- [ ] A small instance matches an independently enumerated oracle.

## Descriptive transfer-lane calibration

- [ ] Historical records are grouped by equipment category and directed OD pair.
- [ ] Unknown categories remain separate and are not pooled with known categories.
- [ ] Travel-time statistics use only completed movements with actual departure/arrival timestamps.
- [ ] Distance and actual-cost quantiles expose their own sample sizes.
- [ ] Failed/cancelled/planned events remain in status counts and are not misclassified as completed travel-time observations.
- [ ] Small samples and absent observations produce explicit warnings.
- [ ] Source SHA-256, row count and provenance are recorded.
- [ ] The descriptive report does not automatically construct or approve a transfer lane.

## Historical data and reproducibility

- [ ] Completed `AssetTransferEventRecord` has timezone-aware actual departure and arrival.
- [ ] Arrival precedes neither departure nor source chronology.
- [ ] If actual cost is provided, a cost-record reference is supplied.
- [ ] PII and exact customer addresses are excluded from model-ready data.
- [ ] Synthetic demonstrations are labelled synthetic in provenance.
- [ ] Schemas are regenerated from canonical Pydantic contracts.
- [ ] All tests pass; source archive and Git Bundle can be restored.

## Explicit non-goals

- [ ] No live dispatch or route optimization is implied.
- [ ] No vehicle tours, driver shifts, congestion, transfer failure probabilities, or uncertain travel-time distributions are claimed.
- [ ] No claim that aggregate MILP output is directly executable as physical-asset schedules is made.
