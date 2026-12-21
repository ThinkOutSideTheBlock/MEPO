# MEPO 0.20 — Reliability-Aware Operational Simulation

**Provenance:** fully synthetic software-validation experiment; not observed equipment reliability or operating evidence.
**Replications:** 40 per policy with the same base seed and independent keyed failure streams.
**Failure model:** constant-rate exponential hazard per 1,000 operating rental hours; no idle failures, ageing or degradation.
**Repair:** triangular response delay + triangular repair duration + post-repair check; recurrent events allowed after repair.
**Customer/listing rule:** a failure does not substitute another Listing or asset; interruptions are measured against the originally selected physical asset.

| Metric | Reliability enabled (mean) | Failure disabled (mean) |
|---|---:|---:|
| deliveries_completed | 33.150 | 33.175 |
| asset_failure_events | 0.650 | 0.000 |
| asset_repairs_completed | 0.650 | 0.000 |
| asset_repairs_ongoing_at_horizon | 0.000 | 0.000 |
| asset_repair_downtime_hours | 4.057 | 0.000 |
| rental_service_interruption_hours | 3.448 | 0.000 |
| asset_repair_cost_toman | 69,500.000 | 0.000 |
| platform_borne_asset_repair_cost_toman | 61,500.000 | 0.000 |
| owner_borne_asset_repair_cost_toman | 8,000.000 | 0.000 |
| platform_contribution_toman | 10,054,022.002 | 10,054,817.626 |
| platform_contribution_after_platform_repair_cost_toman | 9,992,698.438 | 10,054,817.626 |

## Interpretation limits

- A missing reliability policy means no simulated failure event, not an estimated zero failure rate.
- Repair costs are reported separately by cost bearer; platform contribution after platform-borne repair cost is a management metric, not statutory profit.
- The simulator does not model customer compensation, refunds, replacement equipment, insurance recovery, repair crew routing, spare-parts inventory or correlated/common-cause failures.
- The 0.19 synthetic estimator fixture is used only to exercise the estimator-to-simulator adapter. The cost, response-delay and post-repair-check inputs are synthetic assumptions.
- The event trace is selected by a deterministic 50-seed search and its exact seed is in the manifest.
