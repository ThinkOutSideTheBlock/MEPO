"""Condition-index assessment and transparent condition-adjusted failure rates.

The module consumes already-normalized condition indices. It does not infer a
physical health score from raw sensor channels and does not claim causal
maintenance effectiveness. Risk multipliers are analyst-calibrated policy
assumptions and are emitted with provenance.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from math import isfinite
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from mepo.economics.preventive import PreventiveMaintenanceScenario
from mepo.economics.reliability import AssetReliabilityOutput
from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata, stable_payload_hash


class AssetConditionObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    observation_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    observed_at: datetime
    # Normalized degradation index: 0 = best/healthy, 1 = worst/critical.
    degradation_index: UnitInterval
    measurement_basis: Literal["sensor_composite", "inspection_composite", "analyst_assessment"]
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_observation(self):
        if not self.observation_id.strip() or not self.asset_id.strip() or not self.source_note.strip():
            raise ValueError("observation_id, asset_id and source_note must be non-blank")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("observed_at must include a timezone offset")
        return self


class AssetConditionPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str = Field(min_length=1)
    baseline_failure_rate_per_1000_operating_hours: NonNegativeFinite
    warning_threshold: UnitInterval
    maintenance_trigger_threshold: UnitInterval
    critical_threshold: UnitInterval
    multiplier_at_critical: PositiveFinite = Field(ge=1.0)
    severity_exponent: PositiveFinite = 1.0
    max_observation_age_days: StrictInt = Field(gt=0, le=3650)
    trend_window_days: StrictInt = Field(default=90, gt=0, le=3650)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_thresholds(self):
        if not self.asset_id.strip() or not self.source_note.strip():
            raise ValueError("asset_id and source_note must be non-blank")
        if not self.warning_threshold < self.maintenance_trigger_threshold <= self.critical_threshold:
            raise ValueError("thresholds must satisfy warning < maintenance_trigger <= critical")
        return self


class AssetConditionAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str
    status: Literal["unknown", "normal", "warning", "maintenance_due", "critical"]
    latest_observation_id: str | None
    latest_observed_at: datetime | None
    current_degradation_index: UnitInterval | None
    trend_slope_per_day: float | None
    days_to_critical_threshold: NonNegativeFinite | None
    observation_count_in_trend_window: StrictInt = Field(ge=0)
    observation_age_days: NonNegativeFinite | None
    hazard_multiplier: PositiveFinite | None
    baseline_failure_rate_per_1000_operating_hours: NonNegativeFinite
    condition_adjusted_failure_rate_per_1000_operating_hours: NonNegativeFinite | None
    evidence_basis: Literal["observed_condition", "synthetic_condition", "mixed_condition", "missing_or_stale"]
    warnings: list[str] = Field(default_factory=list)


class AssetConditionAssessmentReport(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    assessment_method: str = "normalized_condition_index_with_local_linear_trend_and_analyst_calibrated_hazard_multiplier"
    as_of: datetime
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str
    policy_count: StrictInt = Field(ge=0)
    observation_count: StrictInt = Field(ge=0)
    assessed_count: StrictInt = Field(ge=0)
    unknown_count: StrictInt = Field(ge=0)
    assessments: list[AssetConditionAssessment]
    warnings: list[str] = Field(default_factory=list)
    input_hash: str
    run_metadata: dict


def _linear_slope_days(rows: list[AssetConditionObservation]) -> float | None:
    if len(rows) < 2:
        return None
    origin = min(row.observed_at for row in rows)
    x = np.asarray([(row.observed_at - origin).total_seconds() / 86400.0 for row in rows], dtype=float)
    y = np.asarray([float(row.degradation_index) for row in rows], dtype=float)
    if float(np.ptp(x)) <= 1e-12:
        return None
    slope = float(np.polyfit(x, y, deg=1)[0])
    return slope if isfinite(slope) else None


def assess_asset_conditions(
    observations: list[AssetConditionObservation | dict],
    policies: list[AssetConditionPolicy | dict],
    *,
    as_of: datetime,
    data_provenance: Literal["observed", "synthetic", "mixed"],
    data_provenance_note: str,
) -> AssetConditionAssessmentReport:
    """Assess latest normalized condition and a transparent short-window trend.

    `degradation_index` must already be harmonized to 0 (healthy) .. 1
    (critical). Observations older than the asset policy freshness limit are
    marked unknown and never silently reused as current condition.
    """
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must include a timezone offset")
    if not data_provenance_note.strip():
        raise ValueError("data_provenance_note must be non-blank")
    obs = [row if isinstance(row, AssetConditionObservation) else AssetConditionObservation.model_validate(row)
           for row in observations]
    pol = [row if isinstance(row, AssetConditionPolicy) else AssetConditionPolicy.model_validate(row)
           for row in policies]
    observation_ids = [row.observation_id for row in obs]
    policy_ids = [row.asset_id for row in pol]
    if len(observation_ids) != len(set(observation_ids)):
        raise ValueError("condition observations contain duplicate observation_id values")
    if len(policy_ids) != len(set(policy_ids)):
        raise ValueError("condition policies contain duplicate asset_id values")
    if any(row.observed_at.astimezone(timezone.utc) > as_of.astimezone(timezone.utc) for row in obs):
        raise ValueError("condition observation timestamps cannot be later than as_of")
    known_assets = set(policy_ids)
    unknown_refs = sorted({row.asset_id for row in obs} - known_assets)
    if unknown_refs:
        raise ValueError(f"condition observations reference assets without policies: {unknown_refs[:8]}")

    grouped: dict[str, list[AssetConditionObservation]] = defaultdict(list)
    for row in obs:
        grouped[row.asset_id].append(row)
    results: list[AssetConditionAssessment] = []
    global_warnings: list[str] = []
    for policy in sorted(pol, key=lambda item: item.asset_id):
        rows = sorted(grouped.get(policy.asset_id, []), key=lambda item: item.observed_at)
        if not rows:
            results.append(AssetConditionAssessment(
                asset_id=policy.asset_id, status="unknown", latest_observation_id=None,
                latest_observed_at=None, current_degradation_index=None, trend_slope_per_day=None,
                days_to_critical_threshold=None, observation_count_in_trend_window=0,
                observation_age_days=None, hazard_multiplier=None,
                baseline_failure_rate_per_1000_operating_hours=policy.baseline_failure_rate_per_1000_operating_hours,
                condition_adjusted_failure_rate_per_1000_operating_hours=None,
                evidence_basis="missing_or_stale", warnings=["no condition observations supplied"],
            ))
            continue
        latest = rows[-1]
        age_days = max(0.0, (as_of.astimezone(timezone.utc) - latest.observed_at.astimezone(timezone.utc)).total_seconds() / 86400.0)
        if age_days > int(policy.max_observation_age_days):
            results.append(AssetConditionAssessment(
                asset_id=policy.asset_id, status="unknown", latest_observation_id=latest.observation_id,
                latest_observed_at=latest.observed_at, current_degradation_index=latest.degradation_index,
                trend_slope_per_day=None, days_to_critical_threshold=None,
                observation_count_in_trend_window=0, observation_age_days=age_days,
                hazard_multiplier=None,
                baseline_failure_rate_per_1000_operating_hours=policy.baseline_failure_rate_per_1000_operating_hours,
                condition_adjusted_failure_rate_per_1000_operating_hours=None,
                evidence_basis="missing_or_stale", warnings=[
                    f"latest condition observation is stale ({age_days:.3f} days; maximum {policy.max_observation_age_days})"
                ],
            ))
            continue
        window_start = as_of.timestamp() - int(policy.trend_window_days) * 86400.0
        trend_rows = [row for row in rows if row.observed_at.timestamp() >= window_start]
        slope = _linear_slope_days(trend_rows)
        severity = float(latest.degradation_index)
        if severity >= float(policy.critical_threshold):
            status = "critical"
        elif severity >= float(policy.maintenance_trigger_threshold):
            status = "maintenance_due"
        elif severity >= float(policy.warning_threshold):
            status = "warning"
        else:
            status = "normal"
        days_to_critical = None
        if slope is not None and slope > 1e-12 and severity < float(policy.critical_threshold):
            days_to_critical = max(0.0, (float(policy.critical_threshold) - severity) / slope)
        # Severity is normalized only over the warning-to-critical band. Below
        # warning no hazard uplift is asserted; at/above critical it is capped.
        normalized = max(0.0, min(1.0, (severity - float(policy.warning_threshold)) /
                                  (float(policy.critical_threshold) - float(policy.warning_threshold))))
        multiplier = 1.0 + (float(policy.multiplier_at_critical) - 1.0) * (normalized ** float(policy.severity_exponent))
        adjusted_rate = float(policy.baseline_failure_rate_per_1000_operating_hours) * multiplier
        warnings = []
        if slope is None:
            warnings.append("condition trend is unavailable; fewer than two distinct observation times")
        if days_to_critical is not None:
            warnings.append("days_to_critical is a local linear extrapolation, not a calibrated remaining-useful-life estimate")
        if any(row.measurement_basis == "analyst_assessment" for row in trend_rows):
            warnings.append("at least one trend observation is an analyst assessment rather than a sensor/inspection composite")
        evidence = {
            "observed": "observed_condition", "synthetic": "synthetic_condition", "mixed": "mixed_condition"
        }[data_provenance]
        results.append(AssetConditionAssessment(
            asset_id=policy.asset_id, status=status, latest_observation_id=latest.observation_id,
            latest_observed_at=latest.observed_at, current_degradation_index=severity,
            trend_slope_per_day=slope, days_to_critical_threshold=days_to_critical,
            observation_count_in_trend_window=len(trend_rows), observation_age_days=age_days,
            hazard_multiplier=multiplier,
            baseline_failure_rate_per_1000_operating_hours=policy.baseline_failure_rate_per_1000_operating_hours,
            condition_adjusted_failure_rate_per_1000_operating_hours=adjusted_rate,
            evidence_basis=evidence, warnings=warnings,
        ))
    unknown_count = sum(row.status == "unknown" for row in results)
    if unknown_count:
        global_warnings.append(f"{unknown_count} asset(s) have missing or stale condition evidence; no adjusted rate was emitted")
    payload = {
        "observations": [row.model_dump(mode="json") for row in obs],
        "policies": [row.model_dump(mode="json") for row in pol],
        "as_of": as_of.isoformat(), "data_provenance": data_provenance,
        "data_provenance_note": data_provenance_note,
    }
    return AssetConditionAssessmentReport(
        as_of=as_of, data_provenance=data_provenance, data_provenance_note=data_provenance_note,
        policy_count=len(pol), observation_count=len(obs), assessed_count=len(results) - unknown_count,
        unknown_count=unknown_count, assessments=results, warnings=global_warnings,
        input_hash=stable_payload_hash(payload),
        run_metadata=build_run_metadata(
            "normalized_asset_condition_assessment",
            "latest fresh normalized degradation index with local linear trend and analyst-specified hazard uplift",
            assumptions=[
                "condition indices are already harmonized to 0=healthy and 1=critical",
                "hazard multipliers are analyst-calibrated assumptions, not causal effects or learned failure models",
                "linear time-to-critical projection is diagnostic only and is not a remaining-useful-life forecast",
            ], limitations=[
                "raw heterogeneous sensor channels are not normalized by this module",
                "no Weibull, recurrent-event, survival, covariate or causal maintenance-effect estimator is fitted",
                "stale/missing condition evidence produces unknown status and no adjusted failure rate",
            ], input_payload=payload,
            config_payload={"as_of": as_of.isoformat(), "trend_method": "ordinary_least_squares_over_configured_recent_window"},
        ),
    )



def apply_condition_assessments_to_reliability_output(
    reliability_output: AssetReliabilityOutput | dict,
    report: AssetConditionAssessmentReport | dict,
    *,
    require_current_condition: bool = True,
) -> AssetReliabilityOutput:
    """Apply explicit condition hazard multipliers to per-asset reliability rates.

    Both point estimates and exact Poisson interval endpoints are scaled by
    the analyst-calibrated multiplier. This is a sensitivity transformation,
    not a newly fitted confidence interval. Pooled group estimates remain
    unchanged and are explicitly labelled as baseline summaries.
    """
    base = reliability_output if isinstance(reliability_output, AssetReliabilityOutput) else AssetReliabilityOutput.model_validate(reliability_output)
    parsed = report if isinstance(report, AssetConditionAssessmentReport) else AssetConditionAssessmentReport.model_validate(report)
    assessments = {row.asset_id: row for row in parsed.assessments}
    updated = []
    missing: list[str] = []
    for estimate in base.asset_estimates:
        assessment = assessments.get(estimate.asset_id)
        multiplier = None if assessment is None else assessment.hazard_multiplier
        if multiplier is None:
            missing.append(estimate.asset_id)
            updated.append(estimate.model_copy(update={
                "warnings": list(estimate.warnings) + ["condition adjustment not applied: missing or stale condition evidence"]
            }))
            continue
        factor = float(multiplier)
        rate = float(estimate.failure_rate_per_1000_operating_hours) * factor
        low = float(estimate.failure_rate_ci_lower_per_1000_hours) * factor
        high = float(estimate.failure_rate_ci_upper_per_1000_hours) * factor
        low_mtbf = (1000.0 / high) if high > 0 else None
        high_mtbf = (1000.0 / low) if low > 0 else None
        warnings = list(estimate.warnings) + [
            f"condition-adjusted point rate and Poisson interval scaled by analyst multiplier={factor:.8g}; "
            "interval is a transformed baseline interval, not a refitted condition-model interval"
        ]
        updated.append(estimate.model_copy(update={
            "failure_rate_per_1000_operating_hours": rate,
            "failure_rate_ci_lower_per_1000_hours": low,
            "failure_rate_ci_upper_per_1000_hours": high,
            "mean_time_between_failures_hours": (1000.0 / rate) if rate > 0 else None,
            "mtbf_ci_lower_hours": low_mtbf,
            "mtbf_ci_upper_hours": high_mtbf,
            "warnings": warnings,
        }))
    if missing and require_current_condition:
        raise ValueError(f"condition evidence is missing or stale for reliability asset(s): {sorted(missing)}")
    group_updates = []
    for group in base.group_estimates:
        group_updates.append(group.model_copy(update={
            "warnings": list(group.warnings) + [
                "group estimate remains the unadjusted pooled baseline; use per-asset condition-adjusted estimates for simulation policies"
            ]
        }))
    # The condition multiplier is analyst-calibrated, so an observed base plus
    # observed condition readings still yields a mixed-provenance adjusted rate.
    provenance = "synthetic" if base.report.data_provenance == "synthetic" and parsed.data_provenance == "synthetic" else "mixed"
    report_warnings = list(base.report.warnings) + [
        f"condition assessment {parsed.input_hash} transformed per-asset rates with analyst-calibrated hazard multipliers"
    ]
    if missing:
        report_warnings.append(f"condition adjustment not applied to assets: {sorted(missing)}")
        provenance = "mixed"
    new_run_metadata = dict(base.report.run_metadata)
    new_run_metadata["condition_assessment_hash"] = parsed.input_hash
    new_run_metadata["condition_adjustment_note"] = "Transformed baseline per-asset rates and interval endpoints; no condition likelihood was refitted."
    new_report = base.report.model_copy(update={
        "estimator": "baseline_poisson_asset_reliability_transformed_by_analyst_condition_hazard_multiplier",
        "data_provenance": provenance,
        "data_provenance_note": base.report.data_provenance_note + f" | condition observations provenance={parsed.data_provenance}; hazard multiplier is analyst-calibrated",
        "source_hashes": {**base.report.source_hashes, "condition_assessment": parsed.input_hash},
        "warnings": report_warnings,
        "run_metadata": new_run_metadata,
    })
    return AssetReliabilityOutput(report=new_report, asset_estimates=updated, group_estimates=group_updates)

def apply_condition_assessments_to_preventive_scenario(
    scenario: PreventiveMaintenanceScenario | dict,
    report: AssetConditionAssessmentReport | dict,
    *,
    require_current_condition: bool = True,
) -> PreventiveMaintenanceScenario:
    """Replace task failure rates with current condition-adjusted rates.

    By default every planned maintenance task must have fresh condition
    evidence. `require_current_condition=False` explicitly retains the prior
    baseline rate for tasks without a usable assessment and records that choice.
    """
    model = scenario if isinstance(scenario, PreventiveMaintenanceScenario) else PreventiveMaintenanceScenario.model_validate(scenario)
    parsed = report if isinstance(report, AssetConditionAssessmentReport) else AssetConditionAssessmentReport.model_validate(report)
    by_asset = {row.asset_id: row for row in parsed.assessments}
    payload = model.model_dump(mode="json")
    warnings = []
    for task in payload["tasks"]:
        assessment = by_asset.get(task["asset_id"])
        adjusted = None if assessment is None else assessment.condition_adjusted_failure_rate_per_1000_operating_hours
        if adjusted is None:
            message = f"task {task['task_id']} retained baseline failure rate because condition evidence is missing or stale"
            if require_current_condition:
                raise ValueError(message)
            warnings.append(message)
            continue
        task["failure_rate_per_1000_operating_hours"] = float(adjusted)
        task["source_note"] = (
            f"{task['source_note']} | condition assessment hash={parsed.input_hash}; "
            f"status={assessment.status}; hazard_multiplier={assessment.hazard_multiplier}; "
            f"as_of={parsed.as_of.isoformat()}"
        )
    if warnings:
        payload["data_provenance"] = "synthetic" if model.data_provenance == "synthetic" and parsed.data_provenance == "synthetic" else "mixed"
        payload["data_provenance_note"] += " | condition fallback: " + "; ".join(warnings)
    elif model.data_provenance == "synthetic" and parsed.data_provenance == "synthetic":
        payload["data_provenance"] = "synthetic"
        payload["data_provenance_note"] += f" | synthetic condition assessment hash={parsed.input_hash}"
    else:
        payload["data_provenance"] = "mixed"
        payload["data_provenance_note"] += f" | condition evidence provenance={parsed.data_provenance}; hazard multiplier is analyst-calibrated"
    return PreventiveMaintenanceScenario.model_validate(payload)
