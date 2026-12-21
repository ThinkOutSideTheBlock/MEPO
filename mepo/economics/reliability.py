"""Empirical repairable-asset reliability estimation from service histories.

The estimator uses a constant-rate Poisson failure model (exponential
inter-failure times) with right-censored observation exposure. It is a
management/research estimate, not a condition-monitoring or prognostics model.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, time, timezone
from math import isfinite
from statistics import mean
from typing import Literal
from zoneinfo import ZoneInfo

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from scipy.stats import chi2

from mepo.estimation.contracts import AssetRegistryRecord, AssetServiceEventRecord
from mepo.schemas import NonNegativeFinite, UnitInterval, build_run_metadata, stable_payload_hash


class AssetReliabilityEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str
    equipment_category: str
    model_name: str
    channel: Literal["owned_listing", "third_party_listing"]
    exposure_hours: NonNegativeFinite
    total_service_downtime_hours: NonNegativeFinite
    operating_exposure_hours: NonNegativeFinite
    repair_failure_count: StrictInt = Field(ge=0)
    completed_repair_count: StrictInt = Field(ge=0)
    ongoing_repair_count: StrictInt = Field(ge=0)
    cancelled_service_event_count: StrictInt = Field(ge=0)
    mean_time_between_failures_hours: float | None
    failure_rate_per_1000_operating_hours: NonNegativeFinite
    failure_rate_ci_lower_per_1000_hours: NonNegativeFinite
    failure_rate_ci_upper_per_1000_hours: NonNegativeFinite
    mtbf_ci_lower_hours: float | None
    mtbf_ci_upper_hours: float | None
    operational_availability_fraction: UnitInterval
    mean_time_to_repair_hours: float | None
    median_repair_duration_hours: float | None
    p90_repair_duration_hours: float | None
    warnings: list[str] = Field(default_factory=list)


class ReliabilityGroupEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    equipment_category: str
    model_name: str
    channel: Literal["owned_listing", "third_party_listing"]
    asset_count: StrictInt = Field(ge=0)
    exposure_hours: NonNegativeFinite
    total_service_downtime_hours: NonNegativeFinite
    operating_exposure_hours: NonNegativeFinite
    repair_failure_count: StrictInt = Field(ge=0)
    completed_repair_count: StrictInt = Field(ge=0)
    failure_rate_per_1000_operating_hours: NonNegativeFinite
    failure_rate_ci_lower_per_1000_hours: NonNegativeFinite
    failure_rate_ci_upper_per_1000_hours: NonNegativeFinite
    mean_time_between_failures_hours: float | None
    operational_availability_fraction: UnitInterval
    mean_time_to_repair_hours: float | None
    median_repair_duration_hours: float | None
    p90_repair_duration_hours: float | None
    warnings: list[str] = Field(default_factory=list)


class AssetReliabilityRunReport(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    estimator: str = "constant_rate_repairable_asset_reliability_with_right_censored_exposure"
    failure_model: str = "homogeneous_poisson_failures_equivalent_to_exponential_inter_failure_times"
    observation_start: datetime
    observation_end_exclusive: datetime
    observation_timezone: str
    confidence_level: UnitInterval
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str
    asset_count_registered: StrictInt = Field(ge=0)
    asset_count_estimated: StrictInt = Field(ge=0)
    asset_count_without_observed_failures: StrictInt = Field(ge=0)
    service_event_count: StrictInt = Field(ge=0)
    repair_event_count: StrictInt = Field(ge=0)
    completed_repair_event_count: StrictInt = Field(ge=0)
    ongoing_repair_event_count: StrictInt = Field(ge=0)
    cancelled_event_count: StrictInt = Field(ge=0)
    source_hashes: dict[str, str]
    warnings: list[str] = Field(default_factory=list)
    run_metadata: dict


class AssetReliabilityOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    report: AssetReliabilityRunReport
    asset_estimates: list[AssetReliabilityEstimate]
    group_estimates: list[ReliabilityGroupEstimate]


def _hours(left: datetime, right: datetime) -> float:
    return max(0.0, (right - left).total_seconds() / 3600.0)


def _merge_intervals(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda item: (item[0], item[1]))
    merged: list[tuple[datetime, datetime]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _rate_interval(failures: int, operating_hours: float, confidence_level: float) -> tuple[float, float]:
    """Exact Garwood interval for a Poisson rate, per 1,000 operating hours."""
    if operating_hours <= 0:
        raise ValueError("positive operating exposure is required to estimate a failure rate")
    alpha = 1.0 - confidence_level
    lower = 0.0 if failures == 0 else 0.5 * float(chi2.ppf(alpha / 2.0, 2 * failures))
    upper = 0.5 * float(chi2.ppf(1.0 - alpha / 2.0, 2 * (failures + 1)))
    scale = 1000.0 / operating_hours
    return lower * scale, upper * scale


def _repair_duration_stats(values: list[float]) -> tuple[float | None, float | None, float | None]:
    if not values:
        return None, None, None
    ordered = np.asarray(values, dtype=float)
    return float(np.mean(ordered)), float(np.median(ordered)), float(np.quantile(ordered, 0.90))


def _summarize(
    *, equipment_category: str, model_name: str, channel: str, asset_count: int,
    exposure_hours: float, downtime_hours: float, failures: int,
    completed_repair_durations: list[float], confidence_level: float,
    warnings: list[str] | None = None,
):
    operating = max(0.0, exposure_hours - downtime_hours)
    if operating <= 0:
        raise ValueError(
            f"no operating exposure remains for group {equipment_category}/{model_name}/{channel}; "
            "failure rate is not estimable"
        )
    rate = 1000.0 * failures / operating
    rate_low, rate_high = _rate_interval(failures, operating, confidence_level)
    mtbf = operating / failures if failures > 0 else None
    mtbf_low = 1000.0 / rate_high if rate_high > 0 else None
    mtbf_high = 1000.0 / rate_low if rate_low > 0 else None
    mttr, median, p90 = _repair_duration_stats(completed_repair_durations)
    return {
        "equipment_category": equipment_category,
        "model_name": model_name,
        "channel": channel,
        "asset_count": asset_count,
        "exposure_hours": exposure_hours,
        "total_service_downtime_hours": downtime_hours,
        "operating_exposure_hours": operating,
        "repair_failure_count": failures,
        "completed_repair_count": len(completed_repair_durations),
        "failure_rate_per_1000_operating_hours": rate,
        "failure_rate_ci_lower_per_1000_hours": rate_low,
        "failure_rate_ci_upper_per_1000_hours": rate_high,
        "mean_time_between_failures_hours": mtbf,
        "mtbf_ci_lower_hours": mtbf_low,
        "mtbf_ci_upper_hours": mtbf_high,
        "operational_availability_fraction": operating / exposure_hours if exposure_hours else 0.0,
        "mean_time_to_repair_hours": mttr,
        "median_repair_duration_hours": median,
        "p90_repair_duration_hours": p90,
        "warnings": warnings or [],
    }


def estimate_asset_reliability(
    asset_registry: list[AssetRegistryRecord | dict],
    service_events: list[AssetServiceEventRecord | dict],
    *,
    observation_start: datetime,
    observation_end_exclusive: datetime,
    observation_timezone: str,
    confidence_level: float = 0.95,
    data_provenance: Literal["observed", "synthetic", "mixed"] = "observed",
    data_provenance_note: str,
    source_hashes: dict[str, str] | None = None,
) -> AssetReliabilityOutput:
    """Estimate per-asset and pooled failure rates from service histories.

    Exposure starts at ``first_listed_at`` when available, because first
    platform exposure is the relevant operational start. ``acquired_at`` is
    an explicit fallback and is warned in the report. Completed and ongoing non-cancelled
    service windows reduce operational exposure; overlapping windows are
    unioned so an asset is never counted as unavailable twice. Each repair
    event beginning in the observation window is one observed failure.
    Only repair events completed by the observation cutoff contribute to
    MTTR summaries; ongoing or cutoff-crossing repairs are right-censored.
    """
    zone = ZoneInfo(observation_timezone)
    if observation_start.tzinfo is None or observation_start.utcoffset() is None:
        raise ValueError("observation_start must be timezone-aware")
    if observation_end_exclusive.tzinfo is None or observation_end_exclusive.utcoffset() is None:
        raise ValueError("observation_end_exclusive must be timezone-aware")
    observation_start = observation_start.astimezone(zone)
    observation_end_exclusive = observation_end_exclusive.astimezone(zone)
    if observation_end_exclusive <= observation_start:
        raise ValueError("observation_end_exclusive must follow observation_start")
    if not 0.0 < float(confidence_level) < 1.0:
        raise ValueError("confidence_level must be strictly between 0 and 1")
    if not data_provenance_note.strip():
        raise ValueError("data_provenance_note must be non-blank")

    assets = [x if isinstance(x, AssetRegistryRecord) else AssetRegistryRecord.model_validate(x) for x in asset_registry]
    events = [x if isinstance(x, AssetServiceEventRecord) else AssetServiceEventRecord.model_validate(x) for x in service_events]
    asset_ids = [x.asset_id for x in assets]
    event_ids = [x.service_event_id for x in events]
    if len(asset_ids) != len(set(asset_ids)):
        raise ValueError("asset_registry contains duplicate asset_id values")
    if len(event_ids) != len(set(event_ids)):
        raise ValueError("asset_service_events contains duplicate service_event_id values")
    registry = {x.asset_id: x for x in assets}
    unknown_assets = sorted({x.asset_id for x in events} - set(registry))
    if unknown_assets:
        raise ValueError(f"asset_service_events reference unknown asset IDs: {unknown_assets[:8]}")

    event_by_asset: dict[str, list[AssetServiceEventRecord]] = defaultdict(list)
    for event in events:
        event_by_asset[event.asset_id].append(event)

    estimates: list[AssetReliabilityEstimate] = []
    group_inputs: dict[tuple[str, str, str], list[AssetReliabilityEstimate]] = defaultdict(list)
    completed_durations_by_asset: dict[str, list[float]] = {}
    global_warnings: list[str] = []
    total_failures = total_completed = total_ongoing = total_cancelled = 0
    assets_without_failures = 0

    for asset in sorted(assets, key=lambda x: x.asset_id):
        start_mark = asset.first_listed_at or asset.acquired_at
        start_source = "first_listed_at" if asset.first_listed_at else "acquired_at_fallback"
        if start_mark is None:
            raise ValueError(
                f"asset {asset.asset_id!r} has neither applicable exposure-start timestamp; "
                "do not invent its operating exposure"
            )
        if start_mark.tzinfo is None or start_mark.utcoffset() is None:
            raise ValueError(f"asset {asset.asset_id!r} exposure-start timestamp must include a timezone offset")
        if asset.retired_at is not None and (asset.retired_at.tzinfo is None or asset.retired_at.utcoffset() is None):
            raise ValueError(f"asset {asset.asset_id!r} retired_at timestamp must include a timezone offset")
        if start_source.endswith("fallback"):
            global_warnings.append(f"asset {asset.asset_id}: exposure start uses {start_source}")
        if asset.technical_status == "retired" and asset.retired_at is None:
            raise ValueError(f"retired asset {asset.asset_id!r} requires retired_at to bound exposure")
        end_mark = min(observation_end_exclusive, asset.retired_at or observation_end_exclusive)
        start = max(observation_start, start_mark)
        if end_mark <= start:
            global_warnings.append(f"asset {asset.asset_id}: no exposure inside observation window; excluded")
            continue
        exposure = _hours(start, end_mark)
        intervals: list[tuple[datetime, datetime]] = []
        repairs = 0
        completed_repair_durations: list[float] = []
        ongoing_repairs = 0
        cancelled = 0
        asset_warnings: list[str] = []
        if asset.technical_status == "unknown":
            asset_warnings.append("asset technical_status is unknown; the exposure interval may include non-operational time")
        raw_downtime = 0.0
        for event in event_by_asset.get(asset.asset_id, []):
            if event.status == "cancelled":
                cancelled += 1
                continue
            event_start = event.unavailable_from
            event_end = event.available_again_at or observation_end_exclusive
            clipped_start = max(start, observation_start, event_start)
            clipped_end = min(end_mark, observation_end_exclusive, event_end)
            if clipped_end <= clipped_start:
                continue
            intervals.append((clipped_start, clipped_end))
            raw_downtime += _hours(clipped_start, clipped_end)
            starts_in_observation = start <= event_start < end_mark
            if event.service_type == "repair" and starts_in_observation:
                repairs += 1
                if event.status == "ongoing" or event.available_again_at is None or event.available_again_at > observation_end_exclusive:
                    ongoing_repairs += 1
                else:
                    completed_repair_durations.append(_hours(event_start, event.available_again_at))
        merged = _merge_intervals(intervals)
        downtime = sum(_hours(left, right) for left, right in merged)
        if raw_downtime > downtime + 1e-6:
            asset_warnings.append("overlapping service intervals were unioned to avoid double-counting unavailable hours")
        if downtime > exposure + 1e-6:
            raise RuntimeError(f"merged service downtime exceeds exposure for asset {asset.asset_id}")
        operating = max(0.0, exposure - downtime)
        if operating <= 0:
            raise ValueError(f"asset {asset.asset_id!r} has zero observed operating exposure")
        raw = _summarize(
            equipment_category=asset.equipment_category, model_name=asset.model_name,
            channel=asset.channel, asset_count=1, exposure_hours=exposure,
            downtime_hours=downtime, failures=repairs,
            completed_repair_durations=completed_repair_durations,
            confidence_level=float(confidence_level), warnings=asset_warnings,
        )
        if repairs == 0:
            assets_without_failures += 1
            asset_warnings.append(
                "no repair event observed; MTBF is not estimated and the failure-rate upper confidence bound remains informative"
            )
        if repairs > 0 and not completed_repair_durations:
            asset_warnings.append("repair failures were observed but no repair episode completed within the observation cutoff; MTTR is not estimated")
        estimate = AssetReliabilityEstimate(
            asset_id=asset.asset_id,
            equipment_category=asset.equipment_category,
            model_name=asset.model_name,
            channel=asset.channel,
            exposure_hours=exposure,
            total_service_downtime_hours=downtime,
            operating_exposure_hours=operating,
            repair_failure_count=repairs,
            completed_repair_count=len(completed_repair_durations),
            ongoing_repair_count=ongoing_repairs,
            cancelled_service_event_count=cancelled,
            **{key: raw[key] for key in (
                "mean_time_between_failures_hours", "failure_rate_per_1000_operating_hours",
                "failure_rate_ci_lower_per_1000_hours", "failure_rate_ci_upper_per_1000_hours",
                "mtbf_ci_lower_hours", "mtbf_ci_upper_hours",
                "operational_availability_fraction", "mean_time_to_repair_hours",
                "median_repair_duration_hours", "p90_repair_duration_hours",
            )},
            warnings=asset_warnings,
        )
        estimates.append(estimate)
        completed_durations_by_asset[asset.asset_id] = completed_repair_durations
        group_inputs[(asset.equipment_category, asset.model_name, asset.channel)].append(estimate)
        total_failures += repairs
        total_completed += len(completed_repair_durations)
        total_ongoing += ongoing_repairs
        total_cancelled += cancelled

    if not estimates:
        raise ValueError("no assets have positive exposure inside the observation window")

    groups: list[ReliabilityGroupEstimate] = []
    for (category, model_name, channel), members in sorted(group_inputs.items()):
        exposure = sum(float(x.exposure_hours) for x in members)
        downtime = sum(float(x.total_service_downtime_hours) for x in members)
        failures = sum(int(x.repair_failure_count) for x in members)
        repair_durations = [
            duration
            for member in members
            for duration in completed_durations_by_asset.get(member.asset_id, [])
        ]
        raw = _summarize(
            equipment_category=category, model_name=model_name, channel=channel,
            asset_count=len(members), exposure_hours=exposure,
            downtime_hours=downtime, failures=failures,
            completed_repair_durations=repair_durations,
            confidence_level=float(confidence_level),
            warnings=([] if failures else ["pooled group has no observed repair failures; MTBF is not estimated"]),
        )
        groups.append(ReliabilityGroupEstimate(
            equipment_category=category, model_name=model_name, channel=channel,
            asset_count=len(members), exposure_hours=exposure,
            total_service_downtime_hours=downtime,
            operating_exposure_hours=raw["operating_exposure_hours"],
            repair_failure_count=failures,
            completed_repair_count=len(repair_durations),
            failure_rate_per_1000_operating_hours=raw["failure_rate_per_1000_operating_hours"],
            failure_rate_ci_lower_per_1000_hours=raw["failure_rate_ci_lower_per_1000_hours"],
            failure_rate_ci_upper_per_1000_hours=raw["failure_rate_ci_upper_per_1000_hours"],
            mean_time_between_failures_hours=raw["mean_time_between_failures_hours"],
            operational_availability_fraction=raw["operational_availability_fraction"],
            mean_time_to_repair_hours=raw["mean_time_to_repair_hours"],
            median_repair_duration_hours=raw["median_repair_duration_hours"],
            p90_repair_duration_hours=raw["p90_repair_duration_hours"],
            warnings=raw["warnings"],
        ))

    start_utc = observation_start.astimezone(timezone.utc)
    end_utc = observation_end_exclusive.astimezone(timezone.utc)
    hashes = source_hashes or {}
    metadata = build_run_metadata(
        model_name="asset_reliability_estimation",
        optimality_scope="descriptive pooled and per-asset constant-rate Poisson reliability estimation over explicitly observed operating exposure",
        assumptions=[
            "repair events beginning in the observation window count as failures",
            "all non-cancelled service event intervals reduce availability exposure; overlapping intervals are unioned",
            "ongoing/cutoff-crossing service episodes are right-censored at the observation end",
            "failure events follow a homogeneous Poisson process with constant rate over the observation window",
            "exact Garwood confidence intervals are used for the Poisson event rate",
        ],
        limitations=[
            "no Weibull, covariate-dependent hazard, recurrent-event dependence, or condition-sensor model",
            "MTTR uses completed repair events only; ongoing and cutoff-crossing repairs are excluded from repair-duration summaries",
            "service event records do not distinguish root-cause failures from all corrective repairs; repair starts are used as the failure proxy",
            "inspection, cleaning, calibration and preventive maintenance affect measured availability but do not count as failures",
            "availability is historical time-in-service share, not a forecast guarantee",
            "unknown missing service records and unrecorded off-platform owner repairs cannot be corrected by the estimator",
        ],
        input_payload={
            "assets": [x.model_dump(mode="json") for x in assets],
            "service_events": [x.model_dump(mode="json") for x in events],
            "observation_start": start_utc.isoformat(),
            "observation_end_exclusive": end_utc.isoformat(),
            "observation_timezone": observation_timezone,
            "confidence_level": confidence_level,
        },
        config_payload={"confidence_level": confidence_level, "source_hashes": hashes, "data_provenance": data_provenance, "data_provenance_note": data_provenance_note},
    )
    report = AssetReliabilityRunReport(
        observation_start=observation_start,
        observation_end_exclusive=observation_end_exclusive,
        observation_timezone=observation_timezone,
        confidence_level=confidence_level,
        data_provenance=data_provenance,
        data_provenance_note=data_provenance_note,
        asset_count_registered=len(assets),
        asset_count_estimated=len(estimates),
        asset_count_without_observed_failures=assets_without_failures,
        service_event_count=len(events),
        repair_event_count=total_failures,
        completed_repair_event_count=total_completed,
        ongoing_repair_event_count=total_ongoing,
        cancelled_event_count=total_cancelled,
        source_hashes=hashes,
        warnings=global_warnings,
        run_metadata=metadata,
    )
    return AssetReliabilityOutput(report=report, asset_estimates=estimates, group_estimates=groups)
