"""Exposure-aware temporal arrival calibration for MEPO demand requests.

The estimator fits a multiplicative Poisson main-effects model:

    E[N_{d,h}] = exposure_hours[d,h] * mu * weekday[d] * hour[h]

Hourly and weekday multipliers are normalized to arithmetic mean one. Explicit
coverage is required so missing observation windows are never treated as zero
requests. A small neutral-exposure prior regularizes sparse cells.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from math import isfinite
from typing import Annotated, Iterable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from mepo.estimation.contracts import DemandRequestRecord, validate_unique_ids
from mepo.schemas.contracts import NonNegativeFinite, PositiveFinite


NonNegativeStrictInt = Annotated[StrictInt, Field(ge=0)]


class TemporalExposureRecord(BaseModel):
    """One segment-local calendar date and hour of known source coverage.

    `observed_hours` is between zero and one. Emit rows with zero coverage for
    known source outages; omit only dates/hours outside the declared window.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    local_date: date
    hour_of_day: StrictInt = Field(ge=0, le=23)
    # Up to two local-clock hours can map to the same date/hour during a DST
    # fall-back transition. A value of zero explicitly marks an unobserved cell.
    observed_hours: NonNegativeFinite = Field(le=2.0)
    timezone_name: str = Field(min_length=1)

    @field_validator("timezone_name")
    @classmethod
    def validate_iana_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown IANA timezone: {value}") from exc
        return value


class TemporalArrivalProfileEstimate(BaseModel):
    """Estimated daily base rate and normalized hour/weekday multipliers."""

    model_config = ConfigDict(extra="forbid")

    equipment_category: str
    location_id: str
    timezone_name: str
    baseline_arrivals_per_day: NonNegativeFinite
    hourly_arrival_multipliers: list[NonNegativeFinite] = Field(min_length=24, max_length=24)
    weekday_arrival_multipliers: list[NonNegativeFinite] = Field(min_length=7, max_length=7)
    requests_observed: int = Field(ge=0)
    exposure_hours: PositiveFinite
    exposure_hours_by_hour: list[NonNegativeFinite] = Field(min_length=24, max_length=24)
    exposure_hours_by_weekday: list[NonNegativeFinite] = Field(min_length=7, max_length=7)
    request_counts_by_hour: list[NonNegativeStrictInt] = Field(min_length=24, max_length=24)
    request_counts_by_weekday: list[NonNegativeStrictInt] = Field(min_length=7, max_length=7)
    prior_exposure_hours: NonNegativeFinite
    iterations: int = Field(ge=1)
    converged: bool
    max_parameter_change: NonNegativeFinite
    estimator: str = "exposure_weighted_multiplicative_poisson_ipf"
    limitations: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_profile(self):
        try:
            ZoneInfo(self.timezone_name)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown IANA timezone: {self.timezone_name}") from exc
        if abs(sum(self.hourly_arrival_multipliers) / 24.0 - 1.0) > 1e-7:
            raise ValueError("hourly multipliers must have arithmetic mean one")
        if abs(sum(self.weekday_arrival_multipliers) / 7.0 - 1.0) > 1e-7:
            raise ValueError("weekday multipliers must have arithmetic mean one")
        if sum(self.request_counts_by_hour) != self.requests_observed:
            raise ValueError("hourly request counts do not reconcile to requests_observed")
        if sum(self.request_counts_by_weekday) != self.requests_observed:
            raise ValueError("weekday request counts do not reconcile to requests_observed")
        if abs(sum(self.exposure_hours_by_hour) - self.exposure_hours) > 1e-7:
            raise ValueError("hourly exposure does not reconcile to exposure_hours")
        if abs(sum(self.exposure_hours_by_weekday) - self.exposure_hours) > 1e-7:
            raise ValueError("weekday exposure does not reconcile to exposure_hours")
        return self


def _normalize_mean_one(values: np.ndarray) -> tuple[np.ndarray, float]:
    mean = float(np.mean(values))
    if not isfinite(mean) or mean <= 0:
        raise ValueError("temporal profile is not identifiable from observed coverage")
    return values / mean, mean


def estimate_temporal_arrival_profiles(
    requests: Iterable[DemandRequestRecord],
    coverage: Iterable[TemporalExposureRecord],
    *,
    prior_exposure_hours: float = 24.0,
    max_iterations: int = 500,
    tolerance: float = 1e-9,
) -> list[TemporalArrivalProfileEstimate]:
    """Estimate one profile per equipment-category/location group.

    Request timestamps are converted to the IANA timezone declared in the
    coverage table. Every request must fall into a covered local date/hour.
    Coverage must have positive exposure for every hour-of-day and weekday;
    otherwise those effects are not separately identifiable.
    """
    if isinstance(prior_exposure_hours, bool):
        raise ValueError("prior_exposure_hours must be finite and non-negative")
    try:
        prior_exposure_hours = float(prior_exposure_hours)
    except (TypeError, ValueError) as exc:
        raise ValueError("prior_exposure_hours must be finite and non-negative") from exc
    if not isfinite(prior_exposure_hours) or prior_exposure_hours < 0:
        raise ValueError("prior_exposure_hours must be finite and non-negative")
    if prior_exposure_hours <= 0:
        raise ValueError("prior_exposure_hours must be positive to stabilize sparse temporal cells")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer")
    if isinstance(tolerance, bool):
        raise ValueError("tolerance must be finite and positive")
    try:
        tolerance = float(tolerance)
    except (TypeError, ValueError) as exc:
        raise ValueError("tolerance must be finite and positive") from exc
    if not isfinite(tolerance) or tolerance <= 0:
        raise ValueError("tolerance must be finite and positive")

    request_rows = list(requests)
    coverage_rows = list(coverage)
    if not coverage_rows:
        raise ValueError("explicit hourly coverage records are required")
    validate_unique_ids(request_rows, "request_id")

    by_group_coverage: dict[tuple[str, str], dict[tuple[date, int], TemporalExposureRecord]] = defaultdict(dict)
    timezone_by_group: dict[tuple[str, str], str] = {}
    for row in coverage_rows:
        group = (row.equipment_category, row.location_id)
        previous_timezone = timezone_by_group.setdefault(group, row.timezone_name)
        if previous_timezone != row.timezone_name:
            raise ValueError(f"mixed timezones in temporal coverage for {group}")
        key = (row.local_date, int(row.hour_of_day))
        if key in by_group_coverage[group]:
            raise ValueError(f"duplicate temporal coverage row for {group}, {key}")
        by_group_coverage[group][key] = row

    requests_by_group: dict[tuple[str, str], list[DemandRequestRecord]] = defaultdict(list)
    for request in request_rows:
        requests_by_group[(request.equipment_category, request.location_id)].append(request)

    outputs: list[TemporalArrivalProfileEstimate] = []
    all_groups = sorted(set(by_group_coverage) | set(requests_by_group))
    for group in all_groups:
        cov = by_group_coverage.get(group, {})
        group_requests = requests_by_group.get(group, [])
        if not cov:
            raise ValueError(f"requests exist without hourly coverage records for {group}")
        timezone_name = timezone_by_group[group]
        zone = ZoneInfo(timezone_name)
        exposure = np.zeros((7, 24), dtype=float)
        counts = np.zeros((7, 24), dtype=float)
        for (local_date, hour), row in cov.items():
            exposure[local_date.weekday(), hour] += float(row.observed_hours)
        if np.any(exposure.sum(axis=0) <= 0):
            missing = np.flatnonzero(exposure.sum(axis=0) <= 0).tolist()
            raise ValueError(f"hour-of-day effects not identifiable for {group}; no exposure for hours {missing}")
        if np.any(exposure.sum(axis=1) <= 0):
            missing = np.flatnonzero(exposure.sum(axis=1) <= 0).tolist()
            raise ValueError(f"weekday effects not identifiable for {group}; no exposure for weekdays {missing}")
        # For a two-way main-effects model, positive margins alone are not
        # sufficient: the weekday-hour exposure graph must be connected so
        # the relative scale of all factors is identified.
        adjacency: dict[int, set[int]] = {node: set() for node in range(31)}
        for day_index in range(7):
            for hour_index in range(24):
                if exposure[day_index, hour_index] > 0:
                    day_node = day_index
                    hour_node = 7 + hour_index
                    adjacency[day_node].add(hour_node)
                    adjacency[hour_node].add(day_node)
        visited: set[int] = set()
        stack = [0]
        while stack:
            node = stack.pop()
            if node in visited:
                continue
            visited.add(node)
            stack.extend(adjacency[node] - visited)
        if len(visited) != 31:
            raise ValueError(
                f"weekday-hour exposure design is disconnected for {group}; main effects are not jointly identifiable"
            )

        for request in group_requests:
            local_time = request.request_received_at.astimezone(zone)
            key = (local_time.date(), local_time.hour)
            coverage_row = cov.get(key)
            if coverage_row is None or float(coverage_row.observed_hours) <= 0:
                raise ValueError(
                    f"request {request.request_id} falls in an unobserved temporal cell for {group}: {key}"
                )
            counts[local_time.weekday(), local_time.hour] += 1.0

        total_requests = int(counts.sum())
        total_exposure = float(exposure.sum())
        if total_requests <= 0:
            outputs.append(TemporalArrivalProfileEstimate(
                equipment_category=group[0], location_id=group[1], timezone_name=timezone_name,
                baseline_arrivals_per_day=0.0,
                hourly_arrival_multipliers=[1.0] * 24,
                weekday_arrival_multipliers=[1.0] * 7,
                requests_observed=0, exposure_hours=total_exposure,
                exposure_hours_by_hour=[float(x) for x in exposure.sum(axis=0)],
                exposure_hours_by_weekday=[float(x) for x in exposure.sum(axis=1)],
                request_counts_by_hour=[0] * 24,
                request_counts_by_weekday=[0] * 7,
                prior_exposure_hours=float(prior_exposure_hours), iterations=1,
                converged=False, max_parameter_change=0.0,
                limitations=[
                    "No requests were observed under positive declared coverage; baseline rate is zero for this observation window.",
                    "Hourly and weekday effects are not identified; neutral multipliers are placeholders, not estimated preferences.",
                ],
            ))
            continue
        mu = total_requests / total_exposure
        hour = np.ones(24, dtype=float)
        weekday = np.ones(7, dtype=float)
        max_change = float("inf")
        converged = False

        # Alternating penalized Poisson score updates. The neutral pseudo-
        # exposure contributes the current global rate, shrinking sparse cells
        # toward a flat profile rather than interpreting missingness as zero.
        for iteration in range(1, max_iterations + 1):
            previous_hour = hour.copy()
            previous_weekday = weekday.copy()
            previous_mu = mu

            hour_numerator = counts.sum(axis=0) + prior_exposure_hours * mu
            hour_denominator = mu * (exposure * weekday[:, None]).sum(axis=0) + mu * prior_exposure_hours
            hour = np.divide(hour_numerator, hour_denominator, out=np.ones_like(hour), where=hour_denominator > 0)
            hour, hour_scale = _normalize_mean_one(hour)
            mu *= hour_scale

            weekday_numerator = counts.sum(axis=1) + prior_exposure_hours * mu
            weekday_denominator = mu * (exposure * hour[None, :]).sum(axis=1) + mu * prior_exposure_hours
            weekday = np.divide(
                weekday_numerator, weekday_denominator,
                out=np.ones_like(weekday), where=weekday_denominator > 0,
            )
            weekday, weekday_scale = _normalize_mean_one(weekday)
            mu *= weekday_scale

            fitted_exposure = float((exposure * weekday[:, None] * hour[None, :]).sum())
            if fitted_exposure <= 0 or not isfinite(fitted_exposure):
                raise ValueError(f"temporal profile fit became degenerate for {group}")
            mu = total_requests / fitted_exposure
            max_change = max(
                float(np.max(np.abs(hour - previous_hour))),
                float(np.max(np.abs(weekday - previous_weekday))),
                abs(mu - previous_mu) / max(abs(previous_mu), 1e-12),
            )
            if max_change <= tolerance:
                converged = True
                break

        profile_limitations = [
            "Multiplicative Poisson main-effects model; hour-by-weekday interactions are not fitted.",
            "Neutral prior exposure shrinks sparse cells toward a flat temporal profile.",
            "Seasonality, special events and self-exciting/burst arrivals are not modelled.",
            "The profile is descriptive and is not a causal explanation of customer arrival behaviour.",
        ]
        if not converged:
            profile_limitations.append(
                f"Estimator did not converge within {max_iterations} iterations; treat the fitted multipliers as provisional."
            )

        outputs.append(TemporalArrivalProfileEstimate(
            equipment_category=group[0], location_id=group[1], timezone_name=timezone_name,
            baseline_arrivals_per_day=mu * 24.0,
            hourly_arrival_multipliers=[float(x) for x in hour],
            weekday_arrival_multipliers=[float(x) for x in weekday],
            requests_observed=total_requests, exposure_hours=total_exposure,
            exposure_hours_by_hour=[float(x) for x in exposure.sum(axis=0)],
            exposure_hours_by_weekday=[float(x) for x in exposure.sum(axis=1)],
            request_counts_by_hour=[int(x) for x in counts.sum(axis=0)],
            request_counts_by_weekday=[int(x) for x in counts.sum(axis=1)],
            prior_exposure_hours=float(prior_exposure_hours), iterations=iteration,
            converged=converged, max_parameter_change=max_change,
            limitations=profile_limitations,
        ))
    return outputs
