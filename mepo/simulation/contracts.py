"""Validated input/output contracts for MEPO's event-driven simulator.

These contracts describe research scenarios, not production marketplace entities.
"""
from __future__ import annotations

from typing import Any, Literal
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from mepo.schemas import FiniteFloat, NonNegativeFinite, PositiveFinite, UnitInterval


SYNTHETIC_ASSET_ID_PREFIX = "__mepo_synthetic_asset__:"


class SimulationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class ListingChoiceWeight(SimulationContract):
    listing_id: str = Field(min_length=1)
    probability: NonNegativeFinite


class DurationSurvivalPoint(SimulationContract):
    """A positive-time point on an empirical Kaplan-Meier survival curve."""

    duration_days: PositiveFinite
    survival_probability: UnitInterval


class SimulationSegment(SimulationContract):
    """Poisson arrival process and reduced-form customer choice for one segment."""

    segment_id: str = Field(min_length=1)
    equipment_category: str | None = None
    service_zone_id: str | None = None
    timezone_name: str | None = None
    arrivals_per_day: NonNegativeFinite
    booking_lead_time_hours: PositiveFinite
    supplier_response_cutoff_hours: NonNegativeFinite
    no_purchase_probability: UnitInterval
    listing_choices: list[ListingChoiceWeight]
    customer_cancel_probability: UnitInterval = 0.0
    rental_duration_mean_days: PositiveFinite
    rental_duration_cv: NonNegativeFinite = 0.0
    extension_probability: UnitInterval = 0.0
    extension_days_min: StrictInt = 1
    extension_days_max: StrictInt = 1
    customer_service_tolerance_hours: NonNegativeFinite = 2.0
    # Piecewise-constant non-homogeneous Poisson profile. Multipliers are
    # normalized to mean 1 so arrivals_per_day remains the 24-hour average.
    hourly_arrival_multipliers: list[NonNegativeFinite] = Field(
        default_factory=lambda: [1.0] * 24
    )
    weekday_arrival_multipliers: list[NonNegativeFinite] = Field(
        default_factory=lambda: [1.0] * 7
    )
    # Monday=0 ... Sunday=6 for the first day of the simulation horizon.
    start_weekday_index: StrictInt = Field(default=0, ge=0, le=6)

    @model_validator(mode="after")
    def validate_choice_and_timing(self):
        if self.supplier_response_cutoff_hours >= self.booking_lead_time_hours:
            raise ValueError("supplier response cutoff must be shorter than booking lead time")
        if self.extension_days_min < 1 or self.extension_days_max < self.extension_days_min:
            raise ValueError("extension day bounds must satisfy 1 <= min <= max")
        if (self.equipment_category is None) != (self.service_zone_id is None):
            raise ValueError("equipment_category and service_zone_id must be provided together")
        if self.timezone_name is not None:
            try:
                ZoneInfo(self.timezone_name)
            except ZoneInfoNotFoundError as exc:
                raise ValueError(f"unknown IANA timezone: {self.timezone_name}") from exc
        if not self.listing_choices:
            raise ValueError("at least one listing choice is required")
        if len(self.hourly_arrival_multipliers) != 24:
            raise ValueError("hourly_arrival_multipliers must contain exactly 24 values")
        if len(self.weekday_arrival_multipliers) != 7:
            raise ValueError("weekday_arrival_multipliers must contain exactly 7 values")
        if abs(sum(float(x) for x in self.hourly_arrival_multipliers) / 24.0 - 1.0) > 1e-8:
            raise ValueError("hourly_arrival_multipliers must have arithmetic mean 1")
        if abs(sum(float(x) for x in self.weekday_arrival_multipliers) / 7.0 - 1.0) > 1e-8:
            raise ValueError("weekday_arrival_multipliers must have arithmetic mean 1")
        ids = [row.listing_id for row in self.listing_choices]
        if len(ids) != len(set(ids)):
            raise ValueError("listing choice IDs must be unique within a segment")
        total = float(self.no_purchase_probability) + sum(float(x.probability) for x in self.listing_choices)
        if abs(total - 1.0) > 1e-8:
            raise ValueError("no_purchase_probability plus listing choice probabilities must sum to 1")
        return self


class SimulationListing(SimulationContract):
    """One fixed listing and its physical capacity pool in the simulation."""

    listing_id: str = Field(min_length=1)
    segment_id: str = Field(min_length=1)
    channel: Literal["owned_listing", "third_party_listing"]
    owner_id: str | None = None
    capacity_units: StrictInt = Field(ge=0)
    # Optional stable physical-unit IDs. Reusing an ID across listings means
    # both listings refer to the same indivisible physical unit.
    physical_asset_ids: list[str] = Field(default_factory=list)
    # Optional empirical return-duration distribution converted from a
    # category/location/channel Kaplan-Meier estimate. If absent, the segment
    # lognormal parameters remain the fallback.
    rental_duration_km_curve: list[DurationSurvivalPoint] = Field(default_factory=list)
    duration_profile_source_note: str | None = None
    rental_amount_per_rental_toman: NonNegativeFinite
    delivery_fee_collected_toman: NonNegativeFinite = 0.0
    logistics_cost_per_rental_toman: NonNegativeFinite = 0.0
    platform_service_cost_per_rental_toman: NonNegativeFinite = 0.0
    expected_risk_cost_per_rental_toman: NonNegativeFinite = 0.0
    commission_rate: UnitInterval = 0.0
    delivery_delay_min_hours: NonNegativeFinite = 0.0
    delivery_delay_mode_hours: NonNegativeFinite = 0.0
    delivery_delay_max_hours: NonNegativeFinite = 0.0
    cleaning_hours: NonNegativeFinite = 0.0
    maintenance_probability: UnitInterval = 0.0
    maintenance_downtime_min_hours: NonNegativeFinite = 0.0
    maintenance_downtime_max_hours: NonNegativeFinite = 0.0

    @model_validator(mode="after")
    def validate_listing_semantics(self):
        if self.channel == "owned_listing" and self.owner_id is not None:
            raise ValueError("owned listing must not have owner_id")
        if self.channel == "third_party_listing" and not self.owner_id:
            raise ValueError("third-party listing requires owner_id")
        if self.physical_asset_ids:
            if len(self.physical_asset_ids) != self.capacity_units:
                raise ValueError("physical_asset_ids length must equal capacity_units")
            if any(not x.strip() or x != x.strip() for x in self.physical_asset_ids):
                raise ValueError("physical_asset_ids must be non-empty strings without surrounding whitespace")
            if len(self.physical_asset_ids) != len(set(self.physical_asset_ids)):
                raise ValueError("physical_asset_ids must be unique within a listing")
            if any(x.startswith(SYNTHETIC_ASSET_ID_PREFIX) for x in self.physical_asset_ids):
                raise ValueError("physical_asset_ids cannot use the reserved MEPO synthetic asset ID prefix")
        if self.rental_duration_km_curve:
            times = [float(point.duration_days) for point in self.rental_duration_km_curve]
            survivals = [float(point.survival_probability) for point in self.rental_duration_km_curve]
            if times != sorted(set(times)):
                raise ValueError("rental_duration_km_curve times must be strictly increasing")
            if any(right > left + 1e-10 for left, right in zip(survivals, survivals[1:])):
                raise ValueError("rental_duration_km_curve survival cannot increase")
            if self.duration_profile_source_note is None or not self.duration_profile_source_note.strip():
                raise ValueError("empirical duration curve requires duration_profile_source_note")
        elif self.duration_profile_source_note is not None:
            raise ValueError("duration_profile_source_note requires a non-empty empirical duration curve")
        if self.channel == "owned_listing" and self.commission_rate != 0:
            raise ValueError("owned listing commission_rate must be zero")
        if not self.delivery_delay_min_hours <= self.delivery_delay_mode_hours <= self.delivery_delay_max_hours:
            raise ValueError("listing delivery delay must satisfy min <= mode <= max")
        if self.maintenance_downtime_max_hours < self.maintenance_downtime_min_hours:
            raise ValueError("maintenance downtime max must be >= min")
        return self


class SupplierReliabilityPolicy(SimulationContract):
    """Supplier response/acceptance/delivery behavior, calibrated from MEPO 0.6."""

    owner_id: str = Field(min_length=1)
    # Maximum concurrent units the owner can commit across all their listings.
    # None defaults to the count of distinct physical assets registered under
    # this owner. A lower value represents shared owner-level capacity limits.
    shared_capacity_units: StrictInt | None = Field(default=None, ge=0)
    response_probability: UnitInterval
    response_latency_min_hours: NonNegativeFinite
    response_latency_mode_hours: NonNegativeFinite
    response_latency_max_hours: NonNegativeFinite
    acceptance_probability_given_response: UnitInterval
    fulfilment_probability_given_acceptance: UnitInterval
    delivery_delay_min_hours: NonNegativeFinite
    delivery_delay_mode_hours: NonNegativeFinite
    delivery_delay_max_hours: NonNegativeFinite

    @model_validator(mode="after")
    def validate_triangular_parameters(self):
        if not self.response_latency_min_hours <= self.response_latency_mode_hours <= self.response_latency_max_hours:
            raise ValueError("response latency must satisfy min <= mode <= max")
        if not self.delivery_delay_min_hours <= self.delivery_delay_mode_hours <= self.delivery_delay_max_hours:
            raise ValueError("supplier delivery delay must satisfy min <= mode <= max")
        return self


class EventSimulationConfig(SimulationContract):
    """Scenario for a single policy in MEPO 0.11."""

    scenario_id: str = Field(min_length=1)
    policy_id: str = Field(min_length=1)
    horizon_days: StrictInt = Field(gt=0, le=3650)
    seed: StrictInt = Field(ge=0)
    simulation_start_date: date | None = None
    annual_discount_rate: UnitInterval = 0.0
    payment_processor_fee_rate: UnitInterval = 0.008
    data_provenance: Literal["synthetic", "observed", "mixed"]
    data_provenance_note: str = Field(min_length=1)
    max_generated_requests: StrictInt = Field(default=250_000, ge=1, le=2_000_000)
    segments: list[SimulationSegment]
    listings: list[SimulationListing]
    supplier_policies: list[SupplierReliabilityPolicy] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self):
        if not self.segments or not self.listings:
            raise ValueError("at least one segment and listing are required")
        start_weekdays = {int(segment.start_weekday_index) for segment in self.segments}
        if self.simulation_start_date is not None and start_weekdays != {self.simulation_start_date.weekday()}:
            raise ValueError("segment start_weekday_index must match simulation_start_date")
        if len(start_weekdays) != 1:
            raise ValueError("all segments must use the same start_weekday_index for calendar-consistent reporting")
        segment_ids = [x.segment_id for x in self.segments]
        listing_ids = [x.listing_id for x in self.listings]
        owner_ids = [x.owner_id for x in self.supplier_policies]
        if len(segment_ids) != len(set(segment_ids)):
            raise ValueError("segment IDs must be unique")
        if len(listing_ids) != len(set(listing_ids)):
            raise ValueError("listing IDs must be unique")
        if len(owner_ids) != len(set(owner_ids)):
            raise ValueError("supplier owner IDs must be unique")
        segment_map = {x.segment_id: x for x in self.segments}
        listing_map = {x.listing_id: x for x in self.listings}
        for listing in self.listings:
            segment = segment_map.get(listing.segment_id)
            if segment is not None and listing.rental_duration_km_curve and float(segment.extension_probability) > 0:
                raise ValueError(
                    "segment extension_probability must be zero when any Listing uses an empirical duration curve; "
                    "observed rental episodes already include actual extensions"
                )
        owner_set = set(owner_ids)
        referenced: set[str] = set()
        for listing in self.listings:
            if listing.segment_id not in segment_map:
                raise ValueError(f"listing {listing.listing_id} references unknown segment")
            if listing.channel == "third_party_listing" and listing.owner_id not in owner_set:
                raise ValueError(f"listing {listing.listing_id} references missing supplier policy")
        for segment in self.segments:
            for choice in segment.listing_choices:
                listing = listing_map.get(choice.listing_id)
                if listing is None:
                    raise ValueError(f"segment {segment.segment_id} references unknown listing {choice.listing_id}")
                if listing.segment_id != segment.segment_id:
                    raise ValueError("listing choice segment does not match listing's segment")
                referenced.add(choice.listing_id)
        linked_owners = {x.owner_id for x in self.listings if x.channel == "third_party_listing"}
        if linked_owners != owner_set:
            orphaned_owners = sorted(owner_set - linked_owners)
            raise ValueError(f"supplier policies without third-party listings are not allowed; orphaned={orphaned_owners}")

        # A physical asset may appear in multiple Listings, but its identity,
        # channel, owner and service segment must remain consistent.
        asset_identity: dict[str, tuple[str, str | None, str]] = {}
        owner_assets: dict[str, set[str]] = {owner_id: set() for owner_id in owner_set}
        for listing in self.listings:
            ids = listing.physical_asset_ids or [
                f"{SYNTHETIC_ASSET_ID_PREFIX}{listing.listing_id}:{index + 1}"
                for index in range(listing.capacity_units)
            ]
            identity = (listing.channel, listing.owner_id, listing.segment_id)
            for asset_id in ids:
                previous = asset_identity.get(asset_id)
                if previous is not None and previous != identity:
                    raise ValueError(
                        f"physical asset {asset_id!r} is mapped across incompatible channel/owner/segment identities"
                    )
                asset_identity[asset_id] = identity
                if listing.channel == "third_party_listing":
                    owner_assets[str(listing.owner_id)].add(asset_id)
        owner_policy_map = {x.owner_id: x for x in self.supplier_policies}
        for owner_id, asset_ids in owner_assets.items():
            configured_capacity = owner_policy_map[owner_id].shared_capacity_units
            if configured_capacity is not None and configured_capacity > len(asset_ids):
                raise ValueError(
                    f"owner {owner_id} shared_capacity_units cannot exceed distinct physical assets"
                )
        if referenced != set(listing_ids):
            orphaned = sorted(set(listing_ids) - referenced)
            raise ValueError(f"all simulation listings must appear in a choice set; orphaned={orphaned}")
        return self


class MetricSummary(SimulationContract):
    mean: FiniteFloat
    standard_deviation: NonNegativeFinite
    p05: FiniteFloat
    median: FiniteFloat
    p95: FiniteFloat


class ReplicationResult(SimulationContract):
    replication_index: StrictInt = Field(ge=0)
    seed: StrictInt = Field(ge=0)
    metrics: dict[str, FiniteFloat]
    per_listing: list[dict[str, Any]]
    per_asset: list[dict[str, Any]] = Field(default_factory=list)
    arrival_counts_by_hour: list[StrictInt] = Field(default_factory=list)
    arrival_counts_by_weekday: list[StrictInt] = Field(default_factory=list)
    event_log: list[dict[str, Any]] | None = None

    @model_validator(mode="after")
    def validate_temporal_counts(self):
        if self.arrival_counts_by_hour or self.arrival_counts_by_weekday:
            if len(self.arrival_counts_by_hour) != 24:
                raise ValueError("arrival_counts_by_hour must contain exactly 24 values")
            if len(self.arrival_counts_by_weekday) != 7:
                raise ValueError("arrival_counts_by_weekday must contain exactly 7 values")
            generated = int(self.metrics.get("requests_generated", -1))
            if sum(self.arrival_counts_by_hour) != generated:
                raise ValueError("hourly arrival counts must sum to requests_generated")
            if sum(self.arrival_counts_by_weekday) != generated:
                raise ValueError("weekday arrival counts must sum to requests_generated")
        return self


class SimulationRunReport(SimulationContract):
    model_name: str
    model_version: str
    scenario_id: str
    policy_id: str
    horizon_days: StrictInt
    calendar_start_weekday_index: StrictInt = Field(ge=0, le=6)
    weekday_occurrence_counts: list[StrictInt] = Field(min_length=7, max_length=7)
    replications: StrictInt
    base_seed: StrictInt
    data_provenance: Literal["synthetic", "observed", "mixed"]
    input_sha256: str
    aggregate_metrics: dict[str, MetricSummary]
    per_listing_aggregates: list[dict[str, Any]]
    per_asset_aggregates: list[dict[str, Any]] = Field(default_factory=list)
    hourly_arrival_aggregates: list[MetricSummary] = Field(default_factory=list)
    weekday_arrival_aggregates: list[MetricSummary] = Field(default_factory=list)
    replication_results: list[ReplicationResult]
    limitations: list[str]

    @model_validator(mode="after")
    def validate_temporal_summary_lengths(self):
        if self.hourly_arrival_aggregates and len(self.hourly_arrival_aggregates) != 24:
            raise ValueError("hourly_arrival_aggregates must contain exactly 24 summaries")
        if self.weekday_arrival_aggregates and len(self.weekday_arrival_aggregates) != 7:
            raise ValueError("weekday_arrival_aggregates must contain exactly 7 summaries")
        if sum(self.weekday_occurrence_counts) != self.horizon_days:
            raise ValueError("weekday_occurrence_counts must sum to horizon_days")
        expected = [0] * 7
        for day_index in range(self.horizon_days):
            expected[(self.calendar_start_weekday_index + day_index) % 7] += 1
        if self.weekday_occurrence_counts != expected:
            raise ValueError("weekday_occurrence_counts do not match horizon and calendar start weekday")
        return self


class PolicyComparisonReport(SimulationContract):
    model_name: str
    model_version: str
    replications: StrictInt
    base_seed: StrictInt
    policies: list[SimulationRunReport]
    mean_differences_vs_first_policy: dict[str, dict[str, FiniteFloat]]
    common_random_numbers: bool
