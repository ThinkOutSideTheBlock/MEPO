# MEPO 0.22.0 — Condition-Based Assessment and Spare-Aware Maintenance

## 1. Scope

MEPO 0.22 adds two analytical components:

1. A condition-index assessment layer that converts the latest *externally normalized* condition index into an explicit status, a short-window trend diagnostic and an analyst-calibrated hazard multiplier.
2. A deterministic joint MILP that schedules preventive-maintenance tasks, chooses technician/team-day assignments, places spare-part orders, respects supplier lead times and daily supplier capacity, and conserves inventory while preserving safety stock.

The new components extend rather than replace the 0.19 reliability estimator and 0.21 preventive-maintenance scheduler.

## 2. Condition-index convention

`AssetConditionObservation.degradation_index` is normalized to:

- `0.0`: best / healthy condition;
- `1.0`: worst / critical condition.

MEPO does not transform raw accelerometer, vibration, temperature, voltage, error-code or visual-inspection channels into a common index. The measurement provider or analyst must document the normalization method before ingestion. A row identifies whether the index came from a sensor composite, inspection composite or analyst assessment.

Each asset policy declares warning, maintenance-trigger and critical thresholds, freshness limit, trend window and a hazard-uplift curve. Thresholds must satisfy:

\[
0 \leq w < m \leq c \leq 1.
\]

For a fresh latest condition index `x`, the normalized severity above warning is:

\[
z = \operatorname{clip}\left(\frac{x-w}{c-w}, 0, 1\right).
\]

The policy hazard multiplier is:

\[
M(x)=1+(M_c-1)z^p,
\]

where `M_c` (`multiplier_at_critical`) and `p` (`severity_exponent`) are **analyst-supplied calibration assumptions**. The adjusted rate is:

\[
\lambda_{condition}=\lambda_{baseline} M(x).
\]

Below the warning threshold, `M(x)=1`. At or above critical, the multiplier is capped at `M_c`.

This mapping is not fitted from the condition observations and is not a causal estimate of maintenance effectiveness. Do not select `M_c` or `p` merely to obtain a preferred maintenance recommendation.

## 3. Freshness and trend diagnostics

Only observations at or before the timezone-aware `as_of` timestamp are accepted. A latest observation older than `max_observation_age_days` yields `status="unknown"`, no hazard multiplier and no adjusted failure rate. An asset with no readings is also `unknown`; absence is not treated as healthy.

The recent condition trend is an ordinary least-squares slope of degradation index per day over the policy lookback window. If there are fewer than two distinct observation times, the trend is unavailable. If the slope is positive and the current index is below the critical threshold, `days_to_critical_threshold` is calculated by a local linear extrapolation. It is a diagnostic, **not** a validated remaining-useful-life (RUL) estimate or a probability of failure.

`apply_condition_assessments_to_preventive_scenario` is strict by default. Every asset referenced by a maintenance task must have a fresh assessment. The explicit `require_current_condition=False` option keeps the task's existing baseline rate for missing/stale assets and writes that fallback into scenario provenance.

`apply_condition_assessments_to_reliability_output` creates condition-adjusted per-asset rates for the existing simulation-policy adapter. It scales baseline per-asset point estimates and Poisson confidence-interval endpoints by the same analyst multiplier. Those intervals are transformed baseline intervals, **not** intervals refitted under a condition-dependent failure model. Pooled group estimates remain unchanged and carry a warning; use per-asset estimates to build condition-adjusted simulation policies.

## 4. Joint spare-aware maintenance MILP

The input contract is `SpareAwareMaintenanceScenario`:

- `maintenance_scenario`: the existing MEPO 0.21 task/team scenario;
- `part_requirements`: quantity of each spare part consumed by a maintenance task at a location;
- `inventories`: opening stock, safety stock and daily holding cost by part/location;
- `supplier_options`: deterministic supplier lead time, unit delivered cost, fixed order cost, minimum/maximum order quantity and shared daily supplier capacity.

### Decision variables

- Binary task assignment `z[i,d,k]`: schedule task `i` on day `d` with team `k` (or defer if optional).
- Integer supplier order quantity `q[s,p,l,d]` and binary order activation `y[s,p,l,d]`.
- Integer end-of-day on-hand inventory `I[p,l,d]`.

### Objective

Minimize the combined discounted system cost:

\[
C = C_{maintenance} + C_{parts\ purchase} + C_{inventory\ holding}.
\]

Maintenance candidate costs reuse the 0.21 expected-failure/downtime evaluation. Procurement unit and fixed order costs are discounted at order day. Daily holding cost is discounted at day-end. This is a **total resource-system cost objective**, not platform profit. Procurement/holding payer attribution and platform-only margin optimization are not yet modeled.

### Constraints

1. Every task selects exactly one feasible task-day-team candidate; an optional task can select its defer candidate.
2. Daily technician skill-hour capacity is shared across all tasks assigned to that team/day.
3. Each part/location inventory flow is conserved:

\[
I_{p,l,d}=I_{p,l,d-1}+R_{p,l,d}-U_{p,l,d},
\]

where receipts arrive at the start of the day and maintenance consumption occurs on the selected service day.
4. End-of-day inventory remains at or above the declared safety stock.
5. Order quantity is linked to an order-activation binary and the supplier's min/max order quantities.
6. Daily supplier capacity is shared across all part/location options with the same supplier ID.
7. Every requirement and supplier option must have a matching inventory part/location record.

## 5. Timing and procurement conventions

Lead time is a non-negative integer number of full planning days. An order placed on day `d` with lead time `L` is received at the **start** of day `d+L`. A task can consume the part on that day. Intra-day order cutoffs, partial receipts, supplier delivery reliability, transport capacity and uncertain lead time are outside this version.

`unit_cost_toman` must be the delivered unit cost at the declared inventory location. If delivery is embedded in this price, do not enter it a second time as fixed order cost.

Quantities are integer units. If multiple rows describe the same task/part/location, aggregate the quantity before ingestion; duplicate keys are rejected.

## 6. CLI workflow

### Condition assessment and task-scenario adjustment

```bash
python -m examples.economics.run_condition_assessment \
  --observations data/condition_observations.csv \
  --policies data/condition_policies.csv \
  --as-of 2026-12-22T12:00:00+03:30 \
  --provenance observed \
  --provenance-note "Document source, calibration and observation window" \
  --output-dir outputs/condition \
  --maintenance-scenario-input outputs/preventive/maintenance_scenario.json \
  --maintenance-scenario-output outputs/condition/condition_adjusted_maintenance_scenario.json
```

For a dataset with missing/stale condition readings, the default is to stop when adjusting a task scenario. To explicitly keep baseline rates for those tasks, add `--allow-baseline-for-missing-condition`; the scenario provenance note records that fallback.

### Joint maintenance and parts planning

```bash
python -m examples.economics.run_spare_aware_maintenance_planner \
  --maintenance-scenario outputs/condition/condition_adjusted_maintenance_scenario.json \
  --part-requirements data/maintenance_part_requirements.csv \
  --inventory data/spare_part_inventory.csv \
  --suppliers data/spare_part_supplier_options.csv \
  --provenance observed \
  --provenance-note "Inventory snapshot and supplier quotes reconciled at planning cutoff" \
  --output-dir outputs/spare_aware_maintenance
```

The CLI writes a complete JSON plan, purchase-order CSV, day-by-day inventory projection and the nested maintenance plan. Only an `optimal` plan should be used as a finalized schedule; a time-limited incumbent is not an optimality claim.

### Apply condition-adjusted reliability to the simulator adapter

After the 0.19 reliability estimator and the condition assessment are both available, the following CLI combines their per-asset records. It does not alter pooled group rates; those remain explicitly marked as baseline summaries.

```bash
python -m examples.simulation.build_condition_adjusted_reliability \
  --reliability-report outputs/reliability/asset_reliability_report.json \
  --asset-estimates outputs/reliability/asset_reliability_by_asset.csv \
  --group-estimates outputs/reliability/asset_reliability_by_group.csv \
  --condition-report outputs/condition/condition_assessment_report.json \
  --output-dir outputs/condition_adjusted_reliability
```

The resulting `condition_adjusted_asset_reliability.json` can be passed to the existing `build_asset_reliability_policies.py` workflow. Missing or stale evidence is rejected by default; `--allow-baseline-for-missing-condition` is an explicit fallback.

### Synthetic demonstration

```bash
python -m examples.economics.run_condition_and_spares_demo
```

All generated condition readings, hazard parameters, spare prices, lead times and technician capacities are synthetic test fixtures.

## 7. Limitations

- No raw-sensor feature extraction, sensor fusion or condition-index calibration.
- No Weibull / recurrent-event / survival model with condition covariates; no validated RUL model.
- No causal estimation of maintenance treatment effects. The hazard multiplier is an analyst assumption.
- No stochastic corrective-failure spare consumption; part demand is deterministic from planned tasks only.
- No uncertain lead times, supplier fill-rate/reliability, partial shipments, price uncertainty or substitute parts.
- No inter-location spare transfers, warehouse capacity or shelf-life/expiry constraints.
- No technician travel, route planning, sequence-dependent setup, multiple crews per task or repair queueing.
- Technician-hour capacity is day-pooled; candidate task start times are sequenced deterministically after the MILP.
- The objective minimizes system resource cost; it does not allocate every procurement/holding cost to platform versus owner or maximize platform-only profit.
- Condition-adjusted confidence intervals are transformed baseline Poisson intervals, not refitted uncertainty intervals.

Passing tests validates the implementation and declared mathematical constraints. It does not validate the condition index, hazard curve, supplier quotes, real maintenance outcomes or business economics.
