# ADR-0002: Treat Repair Services as an External Operational Boundary

- **Status:** Accepted
- **Decision date:** 2026-12-23
- **Scope:** MEPO 0.25 and subsequent core roadmap

## Context

The operating model uses external repair providers. The platform does not control contractor capacity, technician assignment, repair queues, repair execution, repair duration, or repair quality. Treating those activities as platform-controlled decisions would create operational authority that does not exist in the business process.

## Decision

1. MEPO must not schedule outsourced repair work, assign technicians, or optimize contractor queues in the core operational model.
2. Contractor assignment, acceptance, pickup/collection, repair milestones, return, quoted cost, actual cost, and quality outcomes are external observations.
3. An asset in an open outsourced-repair case is unavailable to the platform's rental capacity.
4. A returned asset remains unavailable until an explicit, externally verified release update is recorded.
5. A closed repair case does not imply the asset is serviceable. Asset condition must be refreshed independently.
6. Repair turnaround, cost, rework, and contractor differences may be estimated descriptively when sufficient observed data exist. They are not automatically causal contractor effects.
7. Optimization remains focused on decisions the platform actually controls: asset purchase/replacement, capacity positioning, listing/portfolio choices, and platform-controlled logistics.
8. Spare-parts optimization is not part of the core operating path unless the platform has explicit procurement authority. Where parts are procured by the contractor, their effect enters through external service time, cost, and availability observations.

## Consequences

- Historical maintenance modules remain in the repository as research artefacts, but team scheduling and repair execution are not core operational capabilities.
- The 0.25 state reconciler treats repair cases as external state evidence.
- Future empirical repair analysis must account for open/censored cases and must separate SLA commitments from realized turnaround.
- The core roadmap prioritizes state reconciliation and asset availability rather than contractor scheduling.
