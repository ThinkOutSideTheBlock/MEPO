"""Non-parametric rental-duration estimation with right-censored observations."""
from __future__ import annotations

from collections import defaultdict
from math import isfinite
from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mepo.estimation.contracts import RentalDurationRecord, validate_unique_ids
from mepo.schemas.contracts import NonNegativeFinite, PositiveFinite, UnitInterval


class KaplanMeierStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_days: NonNegativeFinite
    at_risk: int = Field(ge=1)
    returned_events: int = Field(ge=0)
    right_censored: int = Field(ge=0)
    survival_probability: UnitInterval


    @model_validator(mode="after")
    def validate_risk_counts(self):
        if self.returned_events + self.right_censored > self.at_risk:
            raise ValueError("events plus censoring cannot exceed the risk set")
        return self


class RentalDurationEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_category: str
    location_id: str
    channel: str
    observations: int = Field(ge=1)
    completed_returns: int = Field(ge=0)
    right_censored_rentals: int = Field(ge=0)
    median_duration_days: NonNegativeFinite | None
    restricted_mean_duration_days: NonNegativeFinite
    restriction_horizon_days: PositiveFinite
    survival_curve: list[KaplanMeierStep]
    estimator: str = "kaplan_meier_with_right_censoring"
    interpretation_warning: str = (
        "The curve estimates time from physical delivery to return under non-informative censoring; "
        "lost assets and informative censoring require separate treatment. RMST is only reported "
        "within the observed follow-up horizon."
    )


    @model_validator(mode="after")
    def validate_summary(self):
        if self.completed_returns + self.right_censored_rentals != self.observations:
            raise ValueError("completed and right-censored counts must sum to observations")
        if self.restricted_mean_duration_days > self.restriction_horizon_days + 1e-8:
            raise ValueError("restricted mean cannot exceed its restriction horizon")
        times = [point.duration_days for point in self.survival_curve]
        if times != sorted(set(times)):
            raise ValueError("survival-curve times must be strictly increasing")
        survival = [point.survival_probability for point in self.survival_curve]
        if any(right > left + 1e-10 for left, right in zip(survival, survival[1:])):
            raise ValueError("Kaplan-Meier survival probability cannot increase over time")
        return self


def kaplan_meier(
    records: Iterable[RentalDurationRecord],
    *,
    restriction_horizon_days: float | None = None,
) -> RentalDurationEstimate:
    rows = list(records)
    if not rows:
        raise ValueError("at least one rental-duration observation is required")
    validate_unique_ids(rows, "rental_id")
    if any(row.is_competing_event for row in rows):
        raise ValueError(
            "Kaplan-Meier return-duration estimator does not accept competing terminal events; "
            "exclude and report lost/written-off episodes or use a competing-risks estimator"
        )
    groups = {(r.equipment_category, r.location_id, r.channel) for r in rows}
    if len(groups) != 1:
        raise ValueError("kaplan_meier expects one category/location/channel group; use grouped_kaplan_meier")
    durations = [(float(r.duration_days), bool(r.event_observed)) for r in rows]
    max_duration = max(duration for duration, _ in durations)
    tau = max_duration if restriction_horizon_days is None else float(restriction_horizon_days)
    if isinstance(restriction_horizon_days, bool) or not isfinite(tau) or tau <= 0:
        raise ValueError("restriction_horizon_days must be finite and positive")
    if tau > max_duration + 1e-12:
        raise ValueError(
            "restriction_horizon_days cannot exceed the maximum observed follow-up; "
            "RMST beyond observed support would require extrapolation"
        )

    survival = 1.0
    at_risk = len(durations)
    previous_time = 0.0
    area = 0.0
    median = None
    curve: list[KaplanMeierStep] = []

    # Include origin as an explicit reproducibility point.
    category, location, channel = next(iter(groups))
    curve.append(KaplanMeierStep(
        duration_days=0.0, at_risk=len(durations), returned_events=0,
        right_censored=0, survival_probability=1.0,
    ))

    all_times = sorted({duration for duration, _ in durations if duration <= tau})
    for time in all_times:
        area += max(0.0, time - previous_time) * survival
        events = sum(1 for duration, observed in durations if duration == time and observed)
        censored = sum(1 for duration, observed in durations if duration == time and not observed)
        if events:
            if at_risk <= 0 or events > at_risk:
                raise ValueError("invalid risk set while constructing Kaplan-Meier curve")
            survival *= (1.0 - events / at_risk)
        if median is None and survival <= 0.5:
            median = time
        curve.append(KaplanMeierStep(
            duration_days=time,
            at_risk=at_risk,
            returned_events=events,
            right_censored=censored,
            survival_probability=survival,
        ))
        at_risk -= events + censored
        previous_time = time

    if tau > previous_time:
        area += (tau - previous_time) * survival

    return RentalDurationEstimate(
        equipment_category=category,
        location_id=location,
        channel=channel,
        observations=len(rows),
        completed_returns=sum(observed for _, observed in durations),
        right_censored_rentals=sum(not observed for _, observed in durations),
        median_duration_days=median,
        restricted_mean_duration_days=area,
        restriction_horizon_days=tau,
        survival_curve=curve,
    )


def grouped_kaplan_meier(
    records: Iterable[RentalDurationRecord],
    *,
    restriction_horizon_days: float | None = None,
) -> list[RentalDurationEstimate]:
    groups = defaultdict(list)
    for row in records:
        groups[(row.equipment_category, row.location_id, row.channel)].append(row)
    return [
        kaplan_meier(group, restriction_horizon_days=restriction_horizon_days)
        for _, group in sorted(groups.items())
    ]
