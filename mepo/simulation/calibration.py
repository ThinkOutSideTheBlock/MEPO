"""Build and apply an empirical calibration bundle for the digital twin."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


from mepo.estimation.contracts import DemandRequestRecord, RentalDurationRecord
from mepo.estimation.duration import RentalDurationEstimate, kaplan_meier
from mepo.estimation.temporal import (
    TemporalArrivalProfileEstimate,
    TemporalExposureRecord,
    estimate_temporal_arrival_profiles,
)
from mepo.schemas.contracts import NonNegativeFinite, PositiveFinite, UnitInterval
from mepo.simulation.contracts import (
    DurationSurvivalPoint,
    EventSimulationConfig,
)


class DurationCalibrationProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    channel: Literal["owned_listing", "third_party_listing"]
    observations: int = Field(ge=1)
    completed_returns: int = Field(ge=1)
    right_censored_rentals: int = Field(ge=0)
    median_duration_days: NonNegativeFinite | None
    restricted_mean_duration_days: NonNegativeFinite
    restriction_horizon_days: PositiveFinite
    survival_curve: list[DurationSurvivalPoint] = Field(min_length=1)
    tail_survival_probability: UnitInterval
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_duration_profile(self):
        if self.completed_returns + self.right_censored_rentals != self.observations:
            raise ValueError("completed_returns + right_censored_rentals must equal observations")
        if self.restriction_horizon_days <= 0:
            raise ValueError("restriction_horizon_days must be positive")
        if not 0 <= self.restricted_mean_duration_days <= self.restriction_horizon_days + 1e-8:
            raise ValueError("restricted mean duration must lie within its restriction horizon")
        times = [float(point.duration_days) for point in self.survival_curve]
        survivals = [float(point.survival_probability) for point in self.survival_curve]
        if times != sorted(set(times)):
            raise ValueError("survival-curve times must be strictly increasing")
        if times[-1] > self.restriction_horizon_days + 1e-8:
            raise ValueError("survival-curve support cannot exceed restriction_horizon_days")
        if any(right > left + 1e-10 for left, right in zip(survivals, survivals[1:])):
            raise ValueError("Kaplan-Meier survival probabilities cannot increase")
        if abs(float(self.tail_survival_probability) - survivals[-1]) > 1e-8:
            raise ValueError("tail_survival_probability must equal the final curve survival value")
        if not self.source_note.strip():
            raise ValueError("duration source_note must not be blank")
        if self.median_duration_days is not None and self.median_duration_days > self.restriction_horizon_days + 1e-8:
            raise ValueError("median duration cannot exceed restriction_horizon_days")
        return self




class CalibrationSourceArtifact(BaseModel):
    """Content fingerprint and row count for one de-identified calibration input."""

    model_config = ConfigDict(extra="forbid")

    source_role: Literal["demand_requests", "temporal_hourly_coverage", "rental_episodes"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    row_count: int = Field(ge=0)


class SimulationCalibrationBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bundle_version: str = "0.11.0"
    data_provenance: Literal["synthetic", "observed", "mixed"]
    provenance_note: str = Field(min_length=1)
    source_artifacts: list[CalibrationSourceArtifact] = Field(default_factory=list)
    temporal_profiles: list[TemporalArrivalProfileEstimate]
    duration_profiles: list[DurationCalibrationProfile]
    excluded_competing_duration_events: int = Field(ge=0)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=lambda: [
        "Temporal effects use a multiplicative Poisson main-effects model, not an hour-by-weekday interaction model.",
        "Kaplan-Meier residual survival beyond observed support is not extrapolated; the simulator holds the asset through the run horizon.",
        "Kaplan-Meier profiles exclude lost/written-off/other competing terminal events; these require a competing-risks estimator.",
        "Service zones are static anchors. This calibration bundle does not infer cross-zone transfers or travel times.",
    ])

    @model_validator(mode="after")
    def validate_source_artifacts(self):
        roles = [item.source_role for item in self.source_artifacts]
        if len(roles) != len(set(roles)):
            raise ValueError("calibration source artifact roles must be unique")
        if roles and set(roles) != {"demand_requests", "temporal_hourly_coverage", "rental_episodes"}:
            raise ValueError("when source artifacts are recorded, all three calibration input roles are required")
        return self


def _duration_profile_from_estimate(estimate: RentalDurationEstimate) -> DurationCalibrationProfile:
    curve = [
        DurationSurvivalPoint(
            duration_days=float(point.duration_days),
            survival_probability=float(point.survival_probability),
        )
        for point in estimate.survival_curve
        if float(point.duration_days) > 0
    ]
    if not curve:
        raise ValueError(
            f"no positive follow-up points for duration profile {(estimate.equipment_category, estimate.location_id, estimate.channel)}"
        )
    if estimate.completed_returns < 1:
        raise ValueError(
            f"no observed return events for duration profile {(estimate.equipment_category, estimate.location_id, estimate.channel)}; "
            "parametric fallback must be used until return events are observed"
        )
    return DurationCalibrationProfile(
        equipment_category=estimate.equipment_category,
        location_id=estimate.location_id,
        channel=estimate.channel,
        observations=estimate.observations,
        completed_returns=estimate.completed_returns,
        right_censored_rentals=estimate.right_censored_rentals,
        median_duration_days=(
            float(estimate.median_duration_days) if estimate.median_duration_days is not None else None
        ),
        restricted_mean_duration_days=float(estimate.restricted_mean_duration_days),
        restriction_horizon_days=float(estimate.restriction_horizon_days),
        survival_curve=curve,
        tail_survival_probability=float(curve[-1].survival_probability),
        source_note=(
            f"Kaplan-Meier; n={estimate.observations}; returns={estimate.completed_returns}; "
            f"right_censored={estimate.right_censored_rentals}; tau={estimate.restriction_horizon_days:.6g} days"
        ),
    )


def build_calibration_bundle(
    requests: list[DemandRequestRecord],
    temporal_coverage: list[TemporalExposureRecord],
    rental_episodes: list[RentalDurationRecord],
    *,
    prior_exposure_hours: float = 24.0,
    provenance_note: str,
    data_provenance: Literal["synthetic", "observed", "mixed"] = "observed",
    source_artifacts: list[CalibrationSourceArtifact] | None = None,
) -> SimulationCalibrationBundle:
    """Estimate temporal arrivals and grouped KM curves from empirical records."""
    if not provenance_note.strip():
        raise ValueError("provenance_note must not be blank")
    temporal = estimate_temporal_arrival_profiles(
        requests, temporal_coverage, prior_exposure_hours=prior_exposure_hours
    )
    groups: dict[tuple[str, str, str], list[RentalDurationRecord]] = defaultdict(list)
    excluded_competing = 0
    for row in rental_episodes:
        if row.is_competing_event:
            excluded_competing += 1
            continue
        groups[(row.equipment_category, row.location_id, row.channel)].append(row)

    duration_profiles: list[DurationCalibrationProfile] = []
    warnings: list[str] = []
    for profile in temporal:
        if profile.requests_observed == 0:
            warnings.append(
                f"No requests observed for temporal group {(profile.equipment_category, profile.location_id)}; "
                "zero baseline is specific to the covered observation window and temporal shape is unestimated."
            )
        elif not profile.converged:
            warnings.append(
                f"Temporal profile {(profile.equipment_category, profile.location_id)} did not converge "
                f"within {profile.iterations} iterations; fitted multipliers are provisional."
            )
    for key, rows in sorted(groups.items()):
        returned = sum(row.event_observed for row in rows)
        if returned == 0:
            warnings.append(
                f"No observed returns for {key}; no KM simulation profile emitted for this group."
            )
            continue
        estimate = kaplan_meier(rows)
        duration_profiles.append(_duration_profile_from_estimate(estimate))
    if excluded_competing:
        warnings.append(
            f"Excluded {excluded_competing} competing terminal duration episode(s) from simple Kaplan-Meier fits."
        )
    if not duration_profiles:
        warnings.append(
            "No usable empirical duration profiles were produced; simulation duration remains parametric unless supplied separately."
        )
    return SimulationCalibrationBundle(
        data_provenance=data_provenance,
        provenance_note=provenance_note,
        source_artifacts=source_artifacts or [],
        temporal_profiles=temporal,
        duration_profiles=duration_profiles,
        excluded_competing_duration_events=excluded_competing,
        warnings=warnings,
    )


def apply_calibration_bundle(
    config: EventSimulationConfig,
    bundle: SimulationCalibrationBundle,
    *,
    require_duration_profiles: bool = False,
    allow_nonconverged_temporal_profiles: bool = False,
) -> EventSimulationConfig:
    """Return a calibrated config; never mutates the caller's validated model.

    Every segment must identify its equipment category and static service zone.
    Temporal profiles are matched on those two identifiers. Duration profiles
    are matched by category, zone and Listing ownership channel.
    """
    temporal_map = {
        (profile.equipment_category, profile.location_id): profile
        for profile in bundle.temporal_profiles
    }
    duration_map = {
        (profile.equipment_category, profile.location_id, profile.channel): profile
        for profile in bundle.duration_profiles
    }
    if len(temporal_map) != len(bundle.temporal_profiles):
        raise ValueError("calibration bundle contains duplicate temporal profile keys")
    if len(duration_map) != len(bundle.duration_profiles):
        raise ValueError("calibration bundle contains duplicate duration profile keys")

    payload: dict[str, Any] = config.model_dump(mode="python")
    calibrated_segments = []
    segment_keys: dict[str, tuple[str, str]] = {}
    for segment in payload["segments"]:
        category = segment.get("equipment_category")
        zone = segment.get("service_zone_id")
        if not category or not zone:
            raise ValueError(
                f"segment {segment['segment_id']} must define equipment_category and service_zone_id before calibration"
            )
        key = (category, zone)
        profile = temporal_map.get(key)
        if profile is None:
            raise ValueError(f"missing temporal calibration profile for segment {segment['segment_id']} / {key}")
        if profile.requests_observed > 0 and not profile.converged and not allow_nonconverged_temporal_profiles:
            raise ValueError(
                f"temporal calibration for segment {segment['segment_id']} did not converge; "
                "re-estimate or explicitly set allow_nonconverged_temporal_profiles=True"
            )
        segment["arrivals_per_day"] = float(profile.baseline_arrivals_per_day)
        segment["hourly_arrival_multipliers"] = list(profile.hourly_arrival_multipliers)
        segment["weekday_arrival_multipliers"] = list(profile.weekday_arrival_multipliers)
        segment["timezone_name"] = profile.timezone_name
        calibrated_segments.append(segment)
        segment_keys[segment["segment_id"]] = key

    calibrated_listings = []
    for listing in payload["listings"]:
        category, zone = segment_keys[listing["segment_id"]]
        key = (category, zone, listing["channel"])
        profile = duration_map.get(key)
        if profile is None:
            if require_duration_profiles:
                raise ValueError(f"missing duration calibration profile for Listing {listing['listing_id']} / {key}")
            calibrated_listings.append(listing)
            continue
        segment = next(item for item in calibrated_segments if item["segment_id"] == listing["segment_id"])
        if float(segment["extension_probability"]) > 0:
            raise ValueError(
                f"segment {segment['segment_id']} has extension_probability > 0; empirical KM duration already includes observed extensions"
            )
        listing["rental_duration_km_curve"] = [point.model_dump(mode="python") for point in profile.survival_curve]
        listing["duration_profile_source_note"] = profile.source_note
        calibrated_listings.append(listing)

    payload["segments"] = calibrated_segments
    payload["listings"] = calibrated_listings
    if config.data_provenance != bundle.data_provenance:
        payload["data_provenance"] = "mixed"
    calibration_note = f"{config.data_provenance_note}; empirical calibration applied: {bundle.provenance_note}"
    if bundle.warnings:
        calibration_note += "; calibration warnings: " + " | ".join(bundle.warnings)
    provisional_groups = [
        (profile.equipment_category, profile.location_id)
        for profile in bundle.temporal_profiles
        if profile.requests_observed > 0 and not profile.converged
    ]
    if provisional_groups and allow_nonconverged_temporal_profiles:
        calibration_note += f"; explicitly accepted non-converged temporal profiles: {provisional_groups}"
    payload["data_provenance_note"] = calibration_note
    return EventSimulationConfig.model_validate(payload)
