"""Canonical empirical-data contracts for MEPO estimation models.

These are analytical research inputs, not application/database entities.
All timestamps must be timezone-aware. Monetary amounts are nominal Toman
unless a row explicitly identifies a different currency.
"""
from __future__ import annotations

from datetime import date, datetime
from calendar import monthrange
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from mepo.schemas.contracts import FiniteFloat, NonNegativeFinite, PositiveFinite, UnitInterval


OwnershipChannel = Literal["owned_listing", "third_party_listing"]
DemandOutcome = Literal[
    "converted_to_rental",
    "lost_no_availability",
    "lost_price",
    "lost_delivery_time",
    "customer_withdrew",
    "cancelled_before_delivery",
    "other_or_unknown",
]


class EstimationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class DemandRequestRecord(EstimationRecord):
    """One row per distinct customer rental-intent/request, including lost demand."""

    request_id: str = Field(min_length=1)
    customer_anon_id: str | None = None
    request_received_at: datetime
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    requested_start_at: datetime | None = None
    requested_duration_days: PositiveFinite | None = None
    outcome: DemandOutcome
    selected_listing_id: str | None = None
    selected_channel: OwnershipChannel | None = None
    quoted_rental_amount_toman: NonNegativeFinite | None = None
    quoted_delivery_fee_toman: NonNegativeFinite | None = None
    source_channel: Literal["phone", "website", "messenger", "referral", "walk_in", "other"]
    lost_reason_note: str | None = None

    @field_validator("request_received_at", "requested_start_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def selected_listing_fields_are_consistent(self):
        if (self.selected_listing_id is None) != (self.selected_channel is None):
            raise ValueError("selected_listing_id and selected_channel must both be present or both be absent")
        if self.outcome == "converted_to_rental" and self.selected_listing_id is None:
            raise ValueError("converted_to_rental requires selected_listing_id and selected_channel")
        if self.outcome == "lost_no_availability" and not self.lost_reason_note:
            # The code is the structured reason; a free-text note is optional.
            return self
        return self


class RentalDurationRecord(EstimationRecord):
    """One row per rental episode that physically reached customer delivery.

    Returned episodes are events. Ongoing episodes are administratively right-censored.
    Lost/written-off/other terminal outcomes are competing events and are retained
    in the dataset but excluded from the simple Kaplan-Meier return estimator.
    """

    rental_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    listing_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    channel: OwnershipChannel
    delivered_at: datetime
    planned_return_at: datetime | None = None
    actual_return_at: datetime | None = None
    observed_through_at: datetime | None = None
    termination_status: Literal["returned", "ongoing", "lost", "written_off", "other_terminal_event"]
    competing_event_at: datetime | None = None

    @field_validator("delivered_at", "planned_return_at", "actual_return_at", "observed_through_at", "competing_event_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_observation_window(self):
        if self.planned_return_at is not None and self.planned_return_at <= self.delivered_at:
            raise ValueError("planned_return_at must be later than delivered_at")
        if self.termination_status == "returned":
            if self.actual_return_at is None or self.competing_event_at is not None:
                raise ValueError("returned episode requires actual_return_at and no competing_event_at")
            if self.actual_return_at <= self.delivered_at:
                raise ValueError("actual_return_at must be later than delivered_at")
            if self.observed_through_at is not None and self.observed_through_at < self.actual_return_at:
                raise ValueError("observed_through_at cannot precede actual_return_at")
        elif self.termination_status == "ongoing":
            if self.actual_return_at is not None or self.competing_event_at is not None:
                raise ValueError("ongoing episode cannot have an actual return or competing event")
            if self.observed_through_at is None or self.observed_through_at <= self.delivered_at:
                raise ValueError("ongoing/right-censored rental requires observed_through_at after delivery")
        else:
            if self.actual_return_at is not None:
                raise ValueError("competing-event episode cannot have actual_return_at")
            if self.competing_event_at is None or self.competing_event_at <= self.delivered_at:
                raise ValueError("competing-event episode requires competing_event_at after delivery")
            if self.observed_through_at is not None and self.observed_through_at < self.competing_event_at:
                raise ValueError("observed_through_at cannot precede competing_event_at")
        return self

    @property
    def duration_days(self) -> float:
        end = self.actual_return_at or self.competing_event_at or self.observed_through_at
        assert end is not None
        return (end - self.delivered_at).total_seconds() / 86400.0

    @property
    def event_observed(self) -> bool:
        return self.termination_status == "returned"

    @property
    def is_competing_event(self) -> bool:
        return self.termination_status in {"lost", "written_off", "other_terminal_event"}


class ListingExposureRecord(EstimationRecord):
    """One row per listing alternative shown in a customer decision set.

    Input for observational customer listing-choice estimation. A row is an
    exposure, not a click or a booking.
    """

    choice_set_id: str = Field(min_length=1)
    request_id: str | None = None
    customer_anon_id: str | None = None
    decision_resolution: Literal["selected", "no_purchase", "pending", "unknown"] = "unknown"
    exposed_at: datetime
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    requested_start_at: datetime | None = None
    requested_duration_days: PositiveFinite | None = None
    listing_id: str = Field(min_length=1)
    channel: OwnershipChannel
    displayed: bool
    chosen: bool
    displayed_rank: StrictInt = Field(ge=1)
    quoted_rental_amount_toman: NonNegativeFinite
    quoted_delivery_fee_toman: NonNegativeFinite
    platform_service_fee_toman: NonNegativeFinite
    refundable_deposit_toman: NonNegativeFinite
    quoted_total_toman: NonNegativeFinite
    expected_delivery_hours: NonNegativeFinite | None = None
    availability_confirmed_at_exposure: bool
    quality_verified_at_exposure: bool

    @field_validator("exposed_at", "requested_start_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_exposure(self):
        if self.chosen and not self.displayed:
            raise ValueError("a listing cannot be chosen unless it was displayed")
        if self.chosen and self.decision_resolution != "selected":
            raise ValueError("a chosen listing requires decision_resolution='selected'")
        if abs(self.quoted_total_toman - (self.quoted_rental_amount_toman + self.quoted_delivery_fee_toman + self.platform_service_fee_toman)) > 0.01:
            raise ValueError("quoted_total_toman must reconcile to rental plus delivery fee")
        return self


class ListingAvailabilitySnapshot(EstimationRecord):
    """One row per listing per snapshot date; historical availability is crucial."""

    snapshot_date: date
    listing_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    channel: OwnershipChannel
    listing_active: bool
    available_units: StrictInt = Field(ge=0)
    asking_rental_amount_per_day_toman: NonNegativeFinite | None = None
    minimum_rental_days: StrictInt = Field(default=1, ge=1)
    snapshot_source: Literal["system_export", "owner_confirmation", "manual_reconstruction"]
    unavailability_reason: Literal["none", "rented", "maintenance", "owner_blocked", "not_listed", "unknown"] | None = None
    confidence_note: str | None = None

    @model_validator(mode="after")
    def inactive_listing_has_no_available_units(self):
        if not self.listing_active and self.available_units != 0:
            raise ValueError("inactive listing must have available_units=0")
        return self


class SupplierOfferEventRecord(EstimationRecord):
    """One actual supply opportunity sent to one independent equipment owner.

    This is an analytical event record, not a workflow command. Repeated
    attempts are separate offers only when the business actually re-issued a
    distinct offer; offers that were never sent must not be reconstructed.
    """

    offer_id: str = Field(min_length=1)
    request_id: str | None = Field(default=None, min_length=1)
    owner_id: str = Field(min_length=1)
    listing_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    channel: Literal["third_party_listing"]
    contract_id: str | None = None
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    offer_context: Literal[
        "customer_selected_listing", "customer_request_shortlist",
        "operational_recovery", "capacity_probe",
    ]
    offered_at: datetime
    response_due_at: datetime
    requested_start_at: datetime
    requested_units: StrictInt = Field(gt=0)
    response_status: Literal[
        "accepted", "partially_accepted", "rejected", "no_response_expired",
        "withdrawn_by_platform", "customer_cancelled_before_response",
        "pending", "unknown",
    ]
    responded_at: datetime | None = None
    response_closed_at: datetime | None = None
    accepted_units: StrictInt | None = Field(default=None, ge=0)
    response_reason: Literal[
        "no_capacity", "schedule_conflict", "asset_unavailable",
        "condition_or_quality", "delivery_unfeasible", "commercial_terms",
        "other", "not_recorded",
    ] | None = None
    fulfillment_status: Literal[
        "not_applicable", "pending", "fulfilled", "partially_fulfilled",
        "owner_cancelled", "owner_no_show", "owner_unable",
        "customer_cancelled_after_acceptance", "platform_cancelled_after_acceptance",
        "unknown",
    ] = "not_applicable"
    fulfillment_resolved_at: datetime | None = None
    fulfilled_units: StrictInt | None = Field(default=None, ge=0)
    rental_id: str | None = None

    @field_validator(
        "offered_at", "response_due_at", "requested_start_at", "responded_at",
        "response_closed_at", "fulfillment_resolved_at",
    )
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_offer_lifecycle(self):
        if self.offer_context != "capacity_probe" and not self.request_id:
            raise ValueError("customer-linked offer contexts require request_id")
        if self.response_due_at <= self.offered_at:
            raise ValueError("response_due_at must be later than offered_at")
        if self.requested_start_at <= self.offered_at:
            raise ValueError("requested_start_at must be later than offered_at")
        if self.responded_at is not None and self.responded_at < self.offered_at:
            raise ValueError("responded_at cannot precede offered_at")
        if self.response_closed_at is not None and self.response_closed_at < self.offered_at:
            raise ValueError("response_closed_at cannot precede offered_at")

        if self.response_status in {"accepted", "partially_accepted", "rejected"}:
            if self.responded_at is None:
                raise ValueError("a recorded owner response requires responded_at")
            if self.response_closed_at is not None:
                raise ValueError("response_closed_at is only for timeout/withdrawal closure")
        elif self.response_status == "no_response_expired":
            if self.responded_at is not None or self.response_closed_at is None:
                raise ValueError("no_response_expired requires response_closed_at and no responded_at")
            if self.response_closed_at < self.response_due_at:
                raise ValueError("no_response_expired cannot close before response_due_at")
        elif self.response_status in {"withdrawn_by_platform", "customer_cancelled_before_response"}:
            if self.responded_at is not None or self.response_closed_at is None:
                raise ValueError("pre-response withdrawal/cancellation requires response_closed_at only")
        elif self.response_status == "pending":
            if self.responded_at is not None or self.response_closed_at is not None:
                raise ValueError("pending offers cannot have response timestamps")
        elif self.response_status == "unknown":
            if self.accepted_units is not None:
                raise ValueError("unknown response outcome cannot specify accepted_units")

        if self.response_status == "accepted":
            if self.accepted_units != self.requested_units:
                raise ValueError("accepted offer must accept all requested_units")
        elif self.response_status == "partially_accepted":
            if self.accepted_units is None or not 0 < self.accepted_units < self.requested_units:
                raise ValueError("partially_accepted requires 0 < accepted_units < requested_units")
        elif self.response_status in {"rejected", "no_response_expired"}:
            if self.accepted_units != 0:
                raise ValueError("rejected and no-response offers must have accepted_units=0")
        elif self.response_status in {
            "withdrawn_by_platform", "customer_cancelled_before_response", "pending", "unknown"
        }:
            if self.accepted_units not in (None, 0):
                raise ValueError("non-response offers cannot have positive accepted_units")

        accepted = self.response_status in {"accepted", "partially_accepted"}
        if not accepted:
            if self.fulfillment_status != "not_applicable":
                raise ValueError("offers without an owner acceptance must have not_applicable fulfillment")
            if self.fulfillment_resolved_at is not None or self.fulfilled_units is not None:
                raise ValueError("offers without acceptance cannot have fulfillment outcomes")
            return self

        if self.fulfillment_status == "not_applicable":
            raise ValueError("an accepted offer requires a fulfillment status")
        if self.fulfillment_status == "pending":
            if self.fulfillment_resolved_at is not None or self.fulfilled_units is not None:
                raise ValueError("pending fulfillment cannot have resolution time or fulfilled_units")
            return self
        if self.fulfillment_status == "unknown":
            if self.fulfilled_units is not None:
                raise ValueError("unknown fulfillment cannot specify fulfilled_units")
            return self

        if self.fulfillment_resolved_at is None:
            raise ValueError("resolved fulfillment status requires fulfillment_resolved_at")
        if self.fulfillment_resolved_at < self.offered_at:
            raise ValueError("fulfillment_resolved_at cannot precede offered_at")
        if self.fulfilled_units is None:
            raise ValueError("resolved fulfillment status requires fulfilled_units")
        if self.fulfilled_units > (self.accepted_units or 0):
            raise ValueError("fulfilled_units cannot exceed accepted_units")

        if self.fulfillment_status == "fulfilled" and self.fulfilled_units != self.accepted_units:
            raise ValueError("fulfilled status requires all accepted units to be fulfilled")
        if self.fulfillment_status == "partially_fulfilled":
            if not 0 < self.fulfilled_units < (self.accepted_units or 0):
                raise ValueError("partially_fulfilled requires 0 < fulfilled_units < accepted_units")
        return self


class CostEventRecord(EstimationRecord):
    """One row per observed or explicitly estimated cost/revenue event."""

    cost_event_id: str = Field(min_length=1)
    occurred_at: datetime
    event_type: Literal[
        "delivery", "collection", "cleaning", "inspection", "maintenance",
        "repair", "insurance", "storage", "payment_fee", "support",
        "acquisition", "setup", "damage_loss", "other",
    ]
    amount_toman: NonNegativeFinite
    quantity: PositiveFinite = 1.0
    booking_id: str | None = None
    rental_id: str | None = None
    financial_transaction_id: str | None = None
    asset_id: str | None = None
    listing_id: str | None = None
    equipment_category: str | None = None
    location_id: str | None = None
    payer: Literal["platform", "independent_owner", "customer", "shared"]
    record_basis: Literal["actual_invoice", "actual_cash_payment", "accounting_record", "estimate"]
    source_reference: str = Field(min_length=1)
    note: str | None = None

    @field_validator("occurred_at")
    @classmethod
    def timestamp_must_be_timezone_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamps must include a timezone offset")
        return value


class AssetRegistryRecord(EstimationRecord):
    """One row per physical unit; do not aggregate incompatible device models."""

    asset_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    channel: OwnershipChannel
    owner_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    acquired_at: datetime | None = None
    purchase_cost_toman: NonNegativeFinite | None = None
    useful_life_months: PositiveFinite | None = None
    residual_value_toman: NonNegativeFinite | None = None
    vehicle_load_units: PositiveFinite | None = None
    technical_status: Literal["verified_operational", "maintenance", "retired", "unknown"]
    first_listed_at: datetime | None = None
    retired_at: datetime | None = None

    @field_validator("acquired_at", "first_listed_at", "retired_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value


class LogisticsObservationRecord(EstimationRecord):
    """One row per actual delivery/collection leg, not a route plan."""

    logistics_event_id: str = Field(min_length=1)
    rental_id: str = Field(min_length=1)
    leg_type: Literal["supplier_to_customer", "customer_to_supplier", "depot_transfer"]
    planned_at: datetime | None = None
    actual_departure_at: datetime | None = None
    actual_arrival_at: datetime | None = None
    distance_km: NonNegativeFinite | None = None
    driver_paid_minutes: NonNegativeFinite | None = None
    service_minutes: NonNegativeFinite | None = None
    vehicle_id: str | None = None
    logistics_provider_id: str | None = None
    actual_cost_toman: NonNegativeFinite | None = None
    cost_record_reference: str | None = None

    @field_validator("planned_at", "actual_departure_at", "actual_arrival_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_leg(self):
        if self.actual_departure_at and self.actual_arrival_at:
            if self.actual_arrival_at < self.actual_departure_at:
                raise ValueError("actual_arrival_at cannot precede departure")
        if self.actual_cost_toman is not None and not self.cost_record_reference:
            raise ValueError("actual_cost_toman requires cost_record_reference")
        return self


def validate_unique_ids(records: list[BaseModel], field_name: str) -> None:
    values = [getattr(record, field_name) for record in records]
    if len(values) != len(set(values)):
        raise ValueError(f"duplicate {field_name} values found")


def validate_choice_sets(records: list[ListingExposureRecord]) -> None:
    """Validate decision-set integrity for listing-choice estimation."""
    grouped: dict[str, list[ListingExposureRecord]] = {}
    for record in records:
        grouped.setdefault(record.choice_set_id, []).append(record)
    for choice_set_id, alternatives in grouped.items():
        listing_ids = [row.listing_id for row in alternatives]
        if len(listing_ids) != len(set(listing_ids)):
            raise ValueError(f"choice set {choice_set_id} contains duplicate listing exposure")
        if not any(row.displayed for row in alternatives):
            raise ValueError(f"choice set {choice_set_id} has no displayed alternatives")
        if any(not row.displayed for row in alternatives):
            raise ValueError(
                f"choice set {choice_set_id} contains an unshown alternative; "
                "only actually displayed listings belong in a choice set"
            )
        chosen_count = sum(1 for row in alternatives if row.chosen)
        if chosen_count > 1:
            raise ValueError(f"choice set {choice_set_id} has more than one selected listing")
        resolutions = {row.decision_resolution for row in alternatives}
        if len(resolutions) != 1:
            raise ValueError(f"choice set {choice_set_id} has inconsistent decision_resolution values")
        resolution = next(iter(resolutions))
        if resolution == "selected" and chosen_count != 1:
            raise ValueError(f"choice set {choice_set_id} is marked selected but has no unique chosen listing")
        if resolution != "selected" and chosen_count != 0:
            raise ValueError(f"choice set {choice_set_id} has a chosen listing but is not resolved as selected")
        # Alternatives in one decision set must refer to the same customer
        # intent and decision moment; otherwise the choice-set likelihood is invalid.
        first = alternatives[0]
        common = (first.request_id, first.customer_anon_id, first.decision_resolution, first.exposed_at,
                  first.equipment_category, first.location_id, first.requested_start_at,
                  first.requested_duration_days)
        for row in alternatives[1:]:
            signature = (row.request_id, row.customer_anon_id, row.decision_resolution, row.exposed_at,
                         row.equipment_category, row.location_id, row.requested_start_at,
                         row.requested_duration_days)
            if signature != common:
                raise ValueError(f"choice set {choice_set_id} mixes different customer intents or exposure moments")
        ranks = [row.displayed_rank for row in alternatives if row.displayed]
        if len(ranks) != len(set(ranks)):
            raise ValueError(f"choice set {choice_set_id} has duplicate displayed ranks")


class AssetTransferEventRecord(EstimationRecord):
    """One actual or scheduled movement of a physical asset between anonymized zones."""

    transfer_event_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    equipment_category: str | None = None
    origin_location_id: str = Field(min_length=1)
    destination_location_id: str = Field(min_length=1)
    status: Literal["planned", "completed", "failed", "cancelled"]
    planned_departure_at: datetime | None = None
    actual_departure_at: datetime | None = None
    actual_arrival_at: datetime | None = None
    distance_km: NonNegativeFinite | None = None
    actual_cost_toman: NonNegativeFinite | None = None
    cost_record_reference: str | None = None
    vehicle_id: str | None = None
    logistics_provider_id: str | None = None
    note: str | None = None

    @field_validator("planned_departure_at", "actual_departure_at", "actual_arrival_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_transfer(self):
        if self.origin_location_id == self.destination_location_id:
            raise ValueError("asset transfer origin and destination must differ")
        if self.actual_arrival_at and self.actual_departure_at:
            if self.actual_arrival_at <= self.actual_departure_at:
                raise ValueError("actual_arrival_at must be later than actual_departure_at")
        if self.status == "completed" and (self.actual_departure_at is None or self.actual_arrival_at is None):
            raise ValueError("completed transfer requires actual departure and arrival timestamps")
        if self.actual_cost_toman is not None and not self.cost_record_reference:
            raise ValueError("actual_cost_toman requires cost_record_reference")
        return self


class SupplierContractRecord(EstimationRecord):
    """One row per owner/category contract version and effective period."""

    contract_id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    effective_from: date
    effective_to_exclusive: date | None = None
    commission_rate: UnitInterval
    commission_base: Literal["equipment_rental_amount"] = "equipment_rental_amount"
    maintenance_responsibility: Literal["platform", "owner", "shared", "unknown"]
    cleaning_responsibility: Literal["platform", "owner", "shared", "unknown"]
    delivery_cost_responsibility: Literal["platform", "owner", "shared", "unknown"]
    settlement_cycle_days: StrictInt = Field(ge=0)

    @model_validator(mode="after")
    def validate_contract(self):
        if self.effective_to_exclusive and self.effective_to_exclusive <= self.effective_from:
            raise ValueError("effective_to_exclusive must follow effective_from")
        return self


class PurchaseQuoteRecord(EstimationRecord):
    """One row per supplier quote for a specified equipment model/location."""

    quote_id: str = Field(min_length=1)
    quote_date: date
    vendor_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    purchase_price_toman: NonNegativeFinite
    setup_cost_toman: NonNegativeFinite
    delivery_installation_cost_toman: NonNegativeFinite
    purchase_lead_days: StrictInt = Field(ge=0)
    warranty_months: StrictInt = Field(ge=0)
    expected_useful_life_months: PositiveFinite | None = None
    expected_residual_value_toman: NonNegativeFinite | None = None
    quote_valid_until: date | None = None
    source_reference: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_quote_dates(self):
        if self.quote_valid_until and self.quote_valid_until < self.quote_date:
            raise ValueError("quote_valid_until cannot precede quote_date")
        return self


class FinancialTransactionRecord(EstimationRecord):
    """One row per cash movement, settlement allocation, or accounting entry.

    ``transaction_role`` distinguishes actual money movement from allocations
    and recognition entries. This prevents a commission allocation from being
    counted as additional cash on top of the gross customer receipt.
    """

    transaction_id: str = Field(min_length=1)
    occurred_at: datetime
    transaction_role: Literal[
        "cash_movement", "settlement_allocation", "revenue_recognition",
        "cost_recognition", "adjustment",
    ]
    transaction_type: Literal[
        "customer_rental_payment", "supplier_payout", "platform_commission",
        "delivery_fee_collected", "delivery_provider_payment", "deposit_received",
        "deposit_refunded", "customer_refund", "payment_processor_fee",
        "tax_collected", "chargeback", "other",
    ]
    direction: Literal["inflow", "outflow"]
    amount_toman: NonNegativeFinite
    status: Literal["settled", "pending", "failed", "reversed"]
    booking_id: str | None = None
    rental_id: str | None = None
    owner_id: str | None = None
    asset_id: str | None = None
    channel: OwnershipChannel | None = None
    payment_method: str | None = None
    record_basis: Literal["bank_statement", "payment_processor", "accounting_record", "cash_receipt", "estimate"]
    external_reference: str = Field(min_length=1)
    note: str | None = None

    @field_validator("occurred_at")
    @classmethod
    def timestamp_must_be_timezone_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamps must include a timezone offset")
        return value


class LocationZoneRecord(EstimationRecord):
    """An anonymized planning zone; never store a customer's street address here."""

    location_id: str = Field(min_length=1)
    city_id: str = Field(min_length=1)
    zone_name: str = Field(min_length=1)
    latitude_centroid: FiniteFloat | None = None
    longitude_centroid: FiniteFloat | None = None
    zone_definition: Literal["neighbourhood_cluster", "postal_area", "grid_cell", "manual_zone"]
    source_reference: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude_centroid is None) != (self.longitude_centroid is None):
            raise ValueError("latitude and longitude must both be present or both be absent")
        if self.latitude_centroid is not None and not -90 <= self.latitude_centroid <= 90:
            raise ValueError("latitude_centroid must be within [-90, 90]")
        if self.longitude_centroid is not None and not -180 <= self.longitude_centroid <= 180:
            raise ValueError("longitude_centroid must be within [-180, 180]")
        return self


class TravelTimeMatrixRecord(EstimationRecord):
    """Observed/road-network travel impedance between anonymized zones."""

    origin_location_id: str = Field(min_length=1)
    destination_location_id: str = Field(min_length=1)
    departure_period: Literal["all_day", "off_peak", "morning_peak", "evening_peak"]
    distance_km: NonNegativeFinite
    travel_minutes: NonNegativeFinite
    source: Literal["road_network_api", "gps_observed", "manual_estimate"]
    observation_count: StrictInt = Field(default=0, ge=0)
    observed_on: date | None = None

    @model_validator(mode="after")
    def validate_od(self):
        if self.origin_location_id == self.destination_location_id and (self.distance_km != 0 or self.travel_minutes != 0):
            raise ValueError("same-zone travel should have zero distance and time unless a documented internal-transfer model is used")
        return self


class LogisticsCapacityRecord(EstimationRecord):
    """Capacity/cost input for owned or contracted delivery resources."""

    resource_id: str = Field(min_length=1)
    provider_id: str = Field(min_length=1)
    resource_type: Literal["platform_owned_vehicle", "contracted_vehicle"]
    vehicle_type: str = Field(min_length=1)
    capacity_units: PositiveFinite
    shift_start_minute_local: NonNegativeFinite
    shift_end_minute_local: NonNegativeFinite
    fixed_activation_cost_toman: NonNegativeFinite
    cost_per_km_toman: NonNegativeFinite
    driver_cost_per_hour_toman: NonNegativeFinite
    effective_from: date
    effective_to_exclusive: date | None = None

    @model_validator(mode="after")
    def validate_capacity_period(self):
        if self.shift_end_minute_local <= self.shift_start_minute_local:
            raise ValueError("shift_end_minute_local must exceed shift_start_minute_local")
        if self.effective_to_exclusive and self.effective_to_exclusive <= self.effective_from:
            raise ValueError("effective_to_exclusive must follow effective_from")
        return self


class RentalExtensionRecord(EstimationRecord):
    """One row per extension request/decision for a delivered rental."""

    extension_event_id: str = Field(min_length=1)
    rental_id: str = Field(min_length=1)
    requested_at: datetime
    previous_planned_return_at: datetime
    new_planned_return_at: datetime | None = None
    outcome: Literal["accepted", "rejected", "withdrawn", "pending"]
    incremental_rental_amount_toman: NonNegativeFinite | None = None
    decision_reason: str | None = None

    @field_validator("requested_at", "previous_planned_return_at", "new_planned_return_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_extension(self):
        if self.outcome == "accepted":
            if self.new_planned_return_at is None or self.new_planned_return_at <= self.previous_planned_return_at:
                raise ValueError("accepted extension requires a later new_planned_return_at")
            if self.incremental_rental_amount_toman is None:
                raise ValueError("accepted extension requires explicit incremental_rental_amount_toman")
        return self


class AssetServiceEventRecord(EstimationRecord):
    """One row per maintenance/cleaning/inspection episode affecting availability."""

    service_event_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    service_type: Literal["preventive_maintenance", "repair", "cleaning", "inspection", "calibration", "other"]
    unavailable_from: datetime
    available_again_at: datetime | None = None
    status: Literal["completed", "ongoing", "cancelled"]
    cost_event_id: str | None = None
    issue_category: str | None = None
    note: str | None = None

    @field_validator("unavailable_from", "available_again_at")
    @classmethod
    def timestamps_must_be_timezone_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_service_period(self):
        if self.status == "completed" and self.available_again_at is None:
            raise ValueError("completed service event requires available_again_at")
        if self.available_again_at is not None and self.available_again_at <= self.unavailable_from:
            raise ValueError("available_again_at must follow unavailable_from")
        return self


class ObservationMetadataRecord(EstimationRecord):
    """Dataset-level provenance and coverage description."""

    dataset_id: str = Field(min_length=1)
    data_provenance: Literal["observed", "mixed", "synthetic"]
    source_system: str = Field(min_length=1)
    extraction_timestamp: datetime
    observation_start: date
    observation_end_exclusive: date
    timezone: str = Field(min_length=1)
    currency: Literal["TOMAN"] = "TOMAN"
    coverage_notes: str = Field(min_length=1)
    known_missing_periods: list[str] = Field(default_factory=list)
    transformation_notes: list[str] = Field(default_factory=list)
    prepared_by_role: str = Field(min_length=1)
    contains_direct_personal_identifiers: bool

    @field_validator("extraction_timestamp")
    @classmethod
    def extraction_timestamp_must_be_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("extraction_timestamp must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_coverage(self):
        if self.observation_end_exclusive <= self.observation_start:
            raise ValueError("observation_end_exclusive must follow observation_start")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"timezone must be a valid IANA timezone: {self.timezone}") from exc
        if self.contains_direct_personal_identifiers:
            raise ValueError("MEPO research datasets must not contain direct personal identifiers")
        return self


class SegmentMonthCoverageRecord(EstimationRecord):
    """Observed exposure days for a category/location/month demand denominator."""

    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    period_start: date
    calendar_days: StrictInt = Field(gt=0)
    observed_days: StrictInt = Field(ge=0)
    coverage_source: str = Field(min_length=1)
    missing_period_note: str | None = None

    @model_validator(mode="after")
    def validate_coverage(self):
        if self.period_start.day != 1:
            raise ValueError("period_start must be the first calendar day of the month")
        expected_days = monthrange(self.period_start.year, self.period_start.month)[1]
        if self.calendar_days != expected_days:
            raise ValueError(f"calendar_days must equal the calendar month length ({expected_days})")
        if self.observed_days > self.calendar_days:
            raise ValueError("observed_days cannot exceed calendar_days")
        if self.observed_days < self.calendar_days and not self.missing_period_note:
            raise ValueError("partial coverage requires missing_period_note")
        return self
