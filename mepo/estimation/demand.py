"""Descriptive demand-arrival estimation with exact Poisson intervals.

This is a baseline estimator, not a causal or seasonal demand forecast. It
requires a request register that includes unfulfilled/no-availability intents
and explicit exposure days when source coverage is incomplete.
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date
from math import isfinite
from typing import Iterable, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.stats import chi2

from mepo.estimation.contracts import DemandRequestRecord, SegmentMonthCoverageRecord, validate_unique_ids
from mepo.schemas.contracts import NonNegativeFinite, PositiveFinite, UnitInterval


class MonthlyDemandEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_category: str
    location_id: str
    period_start: date
    period_end_exclusive: date
    exposure_days: NonNegativeFinite
    calendar_days: PositiveFinite
    coverage_fraction: UnitInterval
    coverage_status: Literal["complete", "partial", "not_observed"]
    request_count: int = Field(ge=0)
    converted_count: int = Field(ge=0)
    unavailable_loss_count: int = Field(ge=0)
    price_loss_count: int = Field(ge=0)
    delivery_time_loss_count: int = Field(ge=0)
    other_or_unknown_count: int = Field(ge=0)
    requests_per_30_days: NonNegativeFinite | None
    confidence_level: UnitInterval
    poisson_ci_low_per_30_days: NonNegativeFinite | None
    poisson_ci_high_per_30_days: NonNegativeFinite | None
    conversion_rate: UnitInterval | None
    unavailability_loss_share: UnitInterval | None
    estimator: str = "constant_rate_poisson_mle_with_exact_poisson_interval"
    interpretation_warning: str = (
        "Descriptive rate conditional on the supplied observation window; not a seasonality-adjusted forecast."
    )


    @model_validator(mode="after")
    def validate_counts_and_rates(self):
        count_parts = (
            self.converted_count + self.unavailable_loss_count + self.price_loss_count
            + self.delivery_time_loss_count + self.other_or_unknown_count
        )
        if count_parts != self.request_count:
            raise ValueError("demand outcome counts must sum to request_count")
        if self.period_end_exclusive <= self.period_start:
            raise ValueError("period_end_exclusive must follow period_start")
        if not 0 < self.confidence_level < 1:
            raise ValueError("confidence_level must be strictly between 0 and 1")
        if self.exposure_days > self.calendar_days + 1e-9:
            raise ValueError("exposure_days cannot exceed days in the observed period window")
        expected_coverage = self.exposure_days / self.calendar_days
        if abs(self.coverage_fraction - expected_coverage) > 1e-8:
            raise ValueError("coverage_fraction must equal exposure_days / calendar_days")
        expected_status = "complete" if expected_coverage >= 1 - 1e-9 else "partial" if expected_coverage > 0 else "not_observed"
        if self.coverage_status != expected_status:
            raise ValueError("coverage_status is inconsistent with exposure coverage")
        if self.coverage_fraction > 1 + 1e-9:
            raise ValueError("coverage_fraction cannot exceed 1")
        if self.requests_per_30_days is None:
            if self.exposure_days != 0 or self.poisson_ci_low_per_30_days is not None or self.poisson_ci_high_per_30_days is not None:
                raise ValueError("unobserved demand must have null rate and confidence interval")
        else:
            if self.exposure_days <= 0 or self.poisson_ci_low_per_30_days is None or self.poisson_ci_high_per_30_days is None:
                raise ValueError("observed demand requires positive exposure and a confidence interval")
            if self.poisson_ci_low_per_30_days > self.poisson_ci_high_per_30_days:
                raise ValueError("Poisson confidence interval lower bound exceeds upper bound")
            expected_rate = self.request_count / self.exposure_days * 30.0
            if abs(self.requests_per_30_days - expected_rate) > 1e-7:
                raise ValueError("requests_per_30_days does not reconcile to count and exposure")
            expected_conversion = self.converted_count / self.request_count if self.request_count else 0.0
            expected_unavailability = self.unavailable_loss_count / self.request_count if self.request_count else 0.0
            if self.conversion_rate is None or abs(self.conversion_rate - expected_conversion) > 1e-8:
                raise ValueError("conversion_rate does not reconcile to request outcomes")
            if self.unavailability_loss_share is None or abs(self.unavailability_loss_share - expected_unavailability) > 1e-8:
                raise ValueError("unavailability_loss_share does not reconcile to request outcomes")
        return self


def _month_windows(start: date, end_exclusive: date):
    cursor = date(start.year, start.month, 1)
    while cursor < end_exclusive:
        if cursor.month == 12:
            next_month = date(cursor.year + 1, 1, 1)
        else:
            next_month = date(cursor.year, cursor.month + 1, 1)
        window_start = max(start, cursor)
        window_end = min(end_exclusive, next_month)
        if window_start < window_end:
            yield window_start, window_end
        cursor = next_month


def _poisson_rate_interval(count: int, exposure_days: float, confidence: float = 0.95):
    alpha = 1.0 - confidence
    low_daily = 0.0 if count == 0 else 0.5 * float(chi2.ppf(alpha / 2.0, 2 * count)) / exposure_days
    high_daily = 0.5 * float(chi2.ppf(1.0 - alpha / 2.0, 2 * (count + 1))) / exposure_days
    return low_daily * 30.0, high_daily * 30.0



def coverage_map_from_records(records: Iterable[SegmentMonthCoverageRecord]) -> dict[tuple[str, str, date], float]:
    """Convert explicit segment/month coverage rows to estimator exposure days."""
    result: dict[tuple[str, str, date], float] = {}
    for row in records:
        key = (row.equipment_category, row.location_id, row.period_start)
        if key in result:
            raise ValueError(f"duplicate segment-month coverage row: {key}")
        result[key] = float(row.observed_days)
    return result


def estimate_monthly_demand(
    requests: Iterable[DemandRequestRecord],
    *,
    observation_start: date,
    observation_end_exclusive: date,
    segments: list[tuple[str, str]] | None = None,
    confidence_level: float = 0.95,
    exposure_days_by_segment_month: dict[tuple[str, str, date], float] | None = None,
) -> list[MonthlyDemandEstimate]:
    """Estimate request rates per 30 calendar days by category/location/month.

    `observation_end_exclusive` is exclusive. `segments` may include segment
    pairs with zero requests so zero-demand months are not silently omitted.
    If `exposure_days_by_segment_month` is omitted, full coverage is assumed.
    For partial or missing source coverage, pass explicit observed exposure days;
    an absent key then means zero observed days, not zero demand.
    """
    if observation_end_exclusive <= observation_start:
        raise ValueError("observation_end_exclusive must be after observation_start")
    if isinstance(confidence_level, bool) or not isfinite(float(confidence_level)) or not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be finite and strictly between 0 and 1")
    rows = list(requests)
    validate_unique_ids(rows, "request_id")
    if any(not (observation_start <= row.request_received_at.date() < observation_end_exclusive) for row in rows):
        raise ValueError("all request rows must fall inside the declared observation window")

    keys = sorted(set(segments or []) | {(row.equipment_category, row.location_id) for row in rows})
    if not keys:
        raise ValueError("segments must be supplied when there are no request rows")

    outputs: list[MonthlyDemandEstimate] = []
    for category, location in keys:
        segment_rows = [r for r in rows if r.equipment_category == category and r.location_id == location]
        for window_start, window_end in _month_windows(observation_start, observation_end_exclusive):
            period_rows = [r for r in segment_rows if window_start <= r.request_received_at.date() < window_end]
            calendar_days = float((window_end - window_start).days)
            month_key = date(window_start.year, window_start.month, 1)
            coverage_key = (category, location, month_key)
            days = (calendar_days if exposure_days_by_segment_month is None
                    else float(exposure_days_by_segment_month.get(coverage_key, 0.0)))
            if not isfinite(days) or days < 0 or days > calendar_days:
                raise ValueError(f"invalid observed exposure days for {coverage_key}: {days}")
            n = len(period_rows)
            if days == 0 and n > 0:
                raise ValueError(f"requests exist but exposure is zero for {coverage_key}")
            converted = sum(r.outcome == "converted_to_rental" for r in period_rows)
            unavailable = sum(r.outcome == "lost_no_availability" for r in period_rows)
            price_loss = sum(r.outcome == "lost_price" for r in period_rows)
            delivery_loss = sum(r.outcome == "lost_delivery_time" for r in period_rows)
            other = n - converted - unavailable - price_loss - delivery_loss
            rate = (n / days * 30.0) if days > 0 else None
            low, high = _poisson_rate_interval(n, days, confidence_level) if days > 0 else (None, None)
            coverage_fraction = days / calendar_days
            outputs.append(MonthlyDemandEstimate(
                equipment_category=category,
                location_id=location,
                period_start=window_start,
                period_end_exclusive=window_end,
                exposure_days=days,
                calendar_days=calendar_days,
                coverage_fraction=coverage_fraction,
                coverage_status=("complete" if coverage_fraction == 1 else "partial" if coverage_fraction > 0 else "not_observed"),
                request_count=n,
                converted_count=converted,
                unavailable_loss_count=unavailable,
                price_loss_count=price_loss,
                delivery_time_loss_count=delivery_loss,
                other_or_unknown_count=other,
                requests_per_30_days=rate,
                confidence_level=confidence_level,
                poisson_ci_low_per_30_days=low,
                poisson_ci_high_per_30_days=high,
                conversion_rate=(converted / n if n else (0.0 if days > 0 else None)),
                unavailability_loss_share=(unavailable / n if n else (0.0 if days > 0 else None)),
            ))
    return outputs
