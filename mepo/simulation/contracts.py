"""Validated input/output contracts for MEPO's event-driven simulator.

These contracts describe research scenarios, not production marketplace entities.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from mepo.schemas import FiniteFloat, NonNegativeFinite, PositiveFinite, UnitInterval


class SimulationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class ListingChoiceWeight(SimulationContract):
    listing_id: str = Field(min_length=1)
    probability: NonNegativeFinite


class SimulationSegment(SimulationContract):
    """Poisson arrival process and reduced-form customer choice for one segment."""

    segment_id: str = Field(min_length=1)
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

    @model_validator(mode="after")
    def validate_choice_and_timing(self):
        if self.supplier_response_cutoff_hours >= self.booking_lead_time_hours:
            raise ValueError("supplier response cutoff must be shorter than booking lead time")
        if self.extension_days_min < 1 or self.extension_days_max < self.extension_days_min:
            raise ValueError("extension day bounds must satisfy 1 <= min <= max")
        if not self.listing_choices:
            raise ValueError("at least one listing choice is required")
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
    """Scenario for a single policy in MEPO 0.9."""

    scenario_id: str = Field(min_length=1)
    policy_id: str = Field(min_length=1)
    horizon_days: StrictInt = Field(gt=0, le=3650)
    seed: StrictInt = Field(ge=0)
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
    event_log: list[dict[str, Any]] | None = None


class SimulationRunReport(SimulationContract):
    model_name: str
    model_version: str
    scenario_id: str
    policy_id: str
    horizon_days: StrictInt
    replications: StrictInt
    base_seed: StrictInt
    data_provenance: Literal["synthetic", "observed", "mixed"]
    input_sha256: str
    aggregate_metrics: dict[str, MetricSummary]
    per_listing_aggregates: list[dict[str, Any]]
    replication_results: list[ReplicationResult]
    limitations: list[str]


class PolicyComparisonReport(SimulationContract):
    model_name: str
    model_version: str
    replications: StrictInt
    base_seed: StrictInt
    policies: list[SimulationRunReport]
    mean_differences_vs_first_policy: dict[str, dict[str, FiniteFloat]]
    common_random_numbers: bool
