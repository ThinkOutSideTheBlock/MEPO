# MEPO 0.20 — Reliability-Aware Operational Digital Twin

## 1. Purpose and scope

MEPO 0.20 injects asset-specific in-rental failures and corrective-repair episodes into the 0.9+ discrete-event simulator. The objective is to let observed reliability estimates affect physical availability, owner capacity, service interruption, repair cost and later deliveries without changing the existing customer choice rule.

This is a research simulation layer, not a condition-monitoring, predictive-maintenance, repair-dispatch or production asset-management system.

## 2. Per-asset reliability policy

`EventSimulationConfig.asset_reliability_policies` accepts at most one `AssetReliabilityPolicy` per physical `asset_id`. The policy must match the listing channel and owner. Third-party assets require the same explicit owner ID already attached to the physical asset. A policy cannot be attached to a synthetic listing-scoped asset unless the policy uses that exact generated ID (real-data calibration should use stable physical IDs).

The failure intensity is expressed as failures per 1,000 operating rental hours. For a constant rate \(\lambda_{1000}\), the simulator samples an exponential time-to-failure:

\[
T_f \sim \operatorname{Exponential}(\lambda_{1000}/1000).
\]

The clock runs only while the unit is actively rented and operating. It pauses while the asset is idle, in repair, or unavailable after return. After a completed repair during an active rental, a new failure clock starts; recurrent failures are therefore possible within the same rental.

All failure draws use deterministic, asset/request/failure-index keyed random streams. Adding reliability policies does not consume the customer-arrival, choice, rental-duration or supplier random streams. Equal scenario/seed inputs reproduce identical outputs.

## 3. Failure and repair event semantics

For each in-rental failure:

1. The selected physical asset is marked as under repair. No second rental can start on that asset.
2. A triangular response delay is sampled using the explicit min/mode/max policy values.
3. A triangular repair duration is sampled, followed by the configured post-repair safety/check interval.
4. The interruption time is the overlap between the repair interval and the customer's active rental interval.
5. If repair completes before the customer return, service resumes on the same physical asset. No other listing or asset is silently substituted.
6. If repair completes after customer return, the asset's release time is extended through repair completion plus the listing's ordinary post-return cleaning/maintenance time. For third-party equipment, the owner-wide shared capacity slot is extended as well.
7. Repair cost is attributed to the declared cost bearer (`platform` or `owner`) and discounted at the failure-event time for the present-value metric.

The simulator does not currently model customer refunds, replacement equipment, service-credit compensation, field technician routing, spare-part shortages, insurance recovery, or repair crew capacity.

## 4. Cost and contribution reporting

Repair costs are reported separately:

- `platform_borne_asset_repair_cost_toman` and its present value;
- `owner_borne_asset_repair_cost_toman` and its present value;
- `asset_repair_cost_toman` total;
- `platform_contribution_after_platform_repair_cost_toman`.

Only platform-borne repair cost is deducted from the platform-contribution metric. Owner-borne costs are kept separate. The contribution measure is still a management contribution metric; it is not statutory profit, full company NPV or a reconciled income statement.

The engine also reports failure counts by channel, completed/ongoing repairs, repair downtime, in-rental service-interruption hours, reliability-policy coverage and per-asset summaries. A missing reliability policy means **failure simulation is disabled for that asset**. It does not mean that the estimated failure rate is zero.

## 5. MEPO 0.19 → 0.20 estimator adapter

The adapter command is:

```bash
python -m examples.simulation.build_asset_reliability_policies \
  --reliability-report /path/to/asset_reliability_report.json \
  --asset-estimates /path/to/asset_reliability_by_asset.csv \
  --policy-economics /path/to/reliability_policy_economics.json \
  --rate-basis upper_confidence_bound \
  --repair-duration-statistic mean \
  --output /path/to/asset_reliability_policies.json
```

The default rate basis is the upper Poisson confidence limit. This is deliberately conservative when the event count is small; zero observed failures therefore does not automatically produce a zero simulated hazard. `point_estimate` is available as an explicit alternative. The selected basis is included in each policy's source note.

The 0.19 report and per-asset table do **not** contain repair costs, third-party owner mapping, repair-response delays or post-repair checks. Those are supplied separately in the JSON file and validated by `ReliabilityPolicyEconomicsInput`. If no completed repair is available for an asset, the adapter requires an explicit repair-duration override. A mixed-provenance estimator output is labelled `analyst_assumption`, not `observed_estimate`.

The adapter also records the 0.19 report provenance, observation window/timezone, selected rate basis and source hashes in the policy note. No source paths are added to the output.

## 6. Input templates and data provenance

- `data/templates/simulation/asset_reliability_policies_template.csv` describes the final per-asset event-simulation policy.
- `data/templates/simulation/reliability_policy_economics_template.json` describes analyst-supplied costs, owner mapping, response delay, repair-duration overrides and post-repair check assumptions.
- `schemas/simulation/asset_reliability_policy.schema.json` validates each simulator policy.
- `schemas/simulation/reliability_policy_economics_input.schema.json` validates the adapter's analyst-input JSON.

The raw operational records remain in `asset_registry.csv` and `asset_service_events.csv`. Do not replace historical records with scenario assumptions, and do not enter direct identifiers or exact customer addresses into MEPO.

## 7. Statistical and operational limitations

- The hazard is homogeneous over observed active rental operating time. No Weibull ageing, covariate effects, degradation, competing failure modes or common-cause failures are modelled.
- Idle failures are not simulated. The source 0.19 estimator uses repair starts as a proxy for failures and assumes recorded event quality/exposure are defensible.
- The current model does not distinguish failure severity. A repair interrupts service but leaves the customer attached to the chosen listing/asset; there is no substitution, refund or customer churn model.
- Third-party repair cost and downtime attribution are analyst-declared. Off-platform owner repairs may be missing from the historical record.
- The event process is conditional on the specified policy. It does not update hazard after a repair based on root cause or observed condition.
- A policy absent from the config disables failure injection for that asset. Analysts must inspect policy coverage before interpreting simulation outputs.
- Repair duration and response delay are simplified triangular distributions. The 0.19 MTTR summary is a point statistic, not a full duration distribution; this version uses the chosen summary as a degenerate triangular distribution unless an explicit interval is provided in a separate configuration workflow.

## 8. Reproducibility

The synthetic demo:

```bash
python -m examples.economics.run_reliability_maintenance_demo
python -m examples.simulation.build_asset_reliability_policies \
  --reliability-report outputs/0.19/reliability_maintenance/asset_reliability_report.json \
  --asset-estimates outputs/0.19/reliability_maintenance/asset_reliability_by_asset.csv \
  --policy-economics outputs/0.20/reliability_aware_demo/policy_economics_synthetic.json \
  --output outputs/0.20/reliability_aware_demo/asset_reliability_policies_from_0_19.json
python -m examples.simulation.run_reliability_aware_demo
```

The example is intentionally synthetic. It demonstrates the adapter and the failure/repair mechanics; its event rates and financial values are not business evidence. The demo uses 40 paired-seed replications for reliability-enabled and failure-disabled runs, plus one deterministic event trace. The manifest contains the input/policy fingerprints and trace seed.
