"""Snapshot-based reconciliation of operational asset states.

This module combines current asset, listing, rental, and outsourced-repair
snapshots. It does not schedule contractors, execute repairs, dispatch vehicles,
or create bookings. Conflicting evidence is surfaced rather than silently
resolved.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StateContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


def _require_aware(value: datetime | None, field_name: str) -> None:
    if value is not None and (value.tzinfo is None or value.utcoffset() is None):
        raise ValueError(f"{field_name} must be timezone-aware")


def _non_blank(value: str, field_name: str) -> None:
    if not value.strip():
        raise ValueError(f"{field_name} must not be blank")


class AssetSnapshotRecord(StateContract):
    """One physical asset; multiple marketplace listings may reference it."""

    asset_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    supply_channel: Literal["platform_owned", "independent_owner"]
    owner_id: str | None = None
    zone_id: str | None = None
    operational_condition: Literal["serviceable", "failed", "retired", "unknown"]
    state_updated_at: datetime

    @model_validator(mode="after")
    def validate_asset(self):
        for name in ("asset_id", "equipment_category"):
            _non_blank(getattr(self, name), name)
        if self.owner_id is not None:
            _non_blank(self.owner_id, "owner_id")
        if self.zone_id is not None:
            _non_blank(self.zone_id, "zone_id")
        if self.supply_channel == "platform_owned" and self.owner_id is not None:
            raise ValueError("platform_owned assets must not have an independent owner_id")
        if self.supply_channel == "independent_owner" and not self.owner_id:
            raise ValueError("independent_owner assets require owner_id")
        _require_aware(self.state_updated_at, "state_updated_at")
        return self


class ListingSnapshotRecord(StateContract):
    listing_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    is_active: bool
    owner_id: str | None = None

    @model_validator(mode="after")
    def validate_listing(self):
        for name in ("listing_id", "asset_id"):
            _non_blank(getattr(self, name), name)
        if self.owner_id is not None:
            _non_blank(self.owner_id, "owner_id")
        return self


class RentalSnapshotRecord(StateContract):
    rental_id: str = Field(min_length=1)
    listing_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    status: Literal[
        "pending_confirmation", "confirmed", "active", "completed", "cancelled", "rejected"
    ]
    starts_at: datetime
    ends_at: datetime

    @model_validator(mode="after")
    def validate_rental(self):
        for name in ("rental_id", "listing_id", "asset_id"):
            _non_blank(getattr(self, name), name)
        _require_aware(self.starts_at, "starts_at")
        _require_aware(self.ends_at, "ends_at")
        if self.ends_at <= self.starts_at:
            raise ValueError("rental ends_at must be later than starts_at")
        if self.starts_at.utcoffset() != self.ends_at.utcoffset():
            # Different offsets are valid for real-world DST changes, but both
            # datetimes still need to describe comparable instants.
            _ = self.starts_at.astimezone(timezone.utc), self.ends_at.astimezone(timezone.utc)
        return self


class OutsourcedRepairCaseSnapshot(StateContract):
    """Externally controlled repair service state observed by the platform."""

    service_case_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    contractor_id: str | None = None
    status: Literal[
        "requested",
        "accepted",
        "collection_scheduled",
        "in_transit_to_contractor",
        "at_contractor",
        "repair_in_progress",
        "repair_completed",
        "in_transit_to_platform",
        "returned_pending_release",
        "released",
        "cancelled",
        "rejected",
    ]
    opened_at: datetime
    last_updated_at: datetime
    accepted_at: datetime | None = None
    collected_at: datetime | None = None
    repair_started_at: datetime | None = None
    repair_completed_at: datetime | None = None
    returned_at: datetime | None = None
    released_at: datetime | None = None
    quoted_cost_toman: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    actual_cost_toman: float | None = Field(default=None, ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_case(self):
        for name in ("service_case_id", "asset_id"):
            _non_blank(getattr(self, name), name)
        if self.contractor_id is not None:
            _non_blank(self.contractor_id, "contractor_id")
        contractor_engaged_statuses = {
            "accepted", "collection_scheduled", "in_transit_to_contractor", "at_contractor",
            "repair_in_progress", "repair_completed", "in_transit_to_platform", "returned_pending_release", "released",
        }
        if self.status in contractor_engaged_statuses and not self.contractor_id:
            raise ValueError(f"{self.status} service cases require contractor_id")
        timestamps = [
            ("opened_at", self.opened_at),
            ("accepted_at", self.accepted_at),
            ("collected_at", self.collected_at),
            ("repair_started_at", self.repair_started_at),
            ("repair_completed_at", self.repair_completed_at),
            ("returned_at", self.returned_at),
            ("released_at", self.released_at),
            ("last_updated_at", self.last_updated_at),
        ]
        present = []
        for name, value in timestamps:
            _require_aware(value, name)
            if value is not None:
                present.append((name, value.astimezone(timezone.utc)))
        # Milestone timestamps may be omitted, but any supplied milestones
        # must preserve the declared process order.
        previous_name, previous_value = present[0]
        for name, value in present[1:]:
            if value < previous_value:
                raise ValueError(f"{name} must not be earlier than {previous_name}")
            previous_name, previous_value = name, value
        if self.actual_cost_toman is not None and self.quoted_cost_toman is None:
            # Actual costs can exist without a quote; no artificial constraint.
            pass
        if self.status == "released" and self.released_at is None:
            raise ValueError("released service cases require released_at")
        if self.status == "returned_pending_release" and self.returned_at is None:
            raise ValueError("returned_pending_release cases require returned_at")
        return self


class OperationalStateSnapshot(StateContract):
    snapshot_id: str = Field(min_length=1)
    as_of: datetime
    assets: list[AssetSnapshotRecord]
    listings: list[ListingSnapshotRecord] = Field(default_factory=list)
    rentals: list[RentalSnapshotRecord] = Field(default_factory=list)
    outsourced_repair_cases: list[OutsourcedRepairCaseSnapshot] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_snapshot(self):
        _non_blank(self.snapshot_id, "snapshot_id")
        _require_aware(self.as_of, "as_of")
        asset_ids = [x.asset_id for x in self.assets]
        listing_ids = [x.listing_id for x in self.listings]
        rental_ids = [x.rental_id for x in self.rentals]
        case_ids = [x.service_case_id for x in self.outsourced_repair_cases]
        for label, values in (
            ("asset_id", asset_ids), ("listing_id", listing_ids),
            ("rental_id", rental_ids), ("service_case_id", case_ids),
        ):
            duplicates = sorted(k for k, v in Counter(values).items() if v > 1)
            if duplicates:
                raise ValueError(f"duplicate {label} values: {duplicates}")
        as_of_utc = self.as_of.astimezone(timezone.utc)
        for asset in self.assets:
            if asset.state_updated_at.astimezone(timezone.utc) > as_of_utc:
                raise ValueError(f"asset {asset.asset_id} state_updated_at must not be after snapshot as_of")
        for case in self.outsourced_repair_cases:
            if case.last_updated_at.astimezone(timezone.utc) > as_of_utc:
                raise ValueError(f"service case {case.service_case_id} last_updated_at must not be after snapshot as_of")
            milestone_values = [
                case.opened_at, case.accepted_at, case.collected_at, case.repair_started_at,
                case.repair_completed_at, case.returned_at, case.released_at,
            ]
            if any(value is not None and value.astimezone(timezone.utc) > as_of_utc for value in milestone_values):
                raise ValueError(f"service case {case.service_case_id} contains a milestone after snapshot as_of")
        assets_by_id = {x.asset_id: x for x in self.assets}
        listings_by_id = {x.listing_id: x for x in self.listings}
        for listing in self.listings:
            asset = assets_by_id.get(listing.asset_id)
            if asset is None:
                raise ValueError(f"listing {listing.listing_id} references unknown asset {listing.asset_id}")
            if asset.supply_channel == "independent_owner" and listing.owner_id != asset.owner_id:
                raise ValueError(f"listing {listing.listing_id} owner_id does not match asset {asset.asset_id}")
            if asset.supply_channel == "platform_owned" and listing.owner_id is not None:
                raise ValueError(f"platform-owned listing {listing.listing_id} must not declare owner_id")
        for rental in self.rentals:
            listing = listings_by_id.get(rental.listing_id)
            if listing is None:
                raise ValueError(f"rental {rental.rental_id} references unknown listing {rental.listing_id}")
            if rental.asset_id != listing.asset_id:
                raise ValueError(f"rental {rental.rental_id} asset_id does not match listing {listing.listing_id}")
        for case in self.outsourced_repair_cases:
            if case.asset_id not in assets_by_id:
                raise ValueError(f"service case {case.service_case_id} references unknown asset {case.asset_id}")
        return self


class AssetOperationalState(StateContract):
    asset_id: str
    equipment_category: str
    supply_channel: Literal["platform_owned", "independent_owner"]
    owner_id: str | None
    zone_id: str | None
    effective_status: Literal[
        "available", "reserved", "rented", "failed", "external_service",
        "awaiting_release", "retired", "unknown", "data_conflict",
    ]
    available_for_new_rental: bool
    marketplace_exposed: bool
    active_listing_ids: list[str]
    active_rental_ids: list[str]
    current_reservation_ids: list[str]
    future_reservation_ids: list[str]
    open_service_case_ids: list[str]
    contractor_ids: list[str]
    next_reservation_at: datetime | None
    state_age_hours: float
    blocked_reasons: list[str]


class ReconciliationDiagnostic(StateContract):
    severity: Literal["info", "warning", "error"]
    code: str
    entity_type: Literal["asset", "listing", "rental", "service_case", "snapshot"]
    entity_id: str
    message: str


class OperationalStateReconciliationResult(StateContract):
    snapshot_id: str
    as_of: datetime
    input_hash: str
    max_asset_state_age_hours: float | None
    asset_count: int
    status_counts: dict[str, int]
    available_asset_count: int
    marketplace_exposed_asset_count: int
    assets: list[AssetOperationalState]
    diagnostics: list[ReconciliationDiagnostic]
    limitations: list[str]


_ACTIVE_SERVICE_STATUSES = {
    "requested", "accepted", "collection_scheduled", "in_transit_to_contractor",
    "at_contractor", "repair_in_progress", "repair_completed", "in_transit_to_platform",
}
_AWAITING_RELEASE_STATUSES = {"returned_pending_release"}


def reconcile_operational_state(
    snapshot: OperationalStateSnapshot | dict,
    *,
    max_asset_state_age_hours: float | None = None,
) -> OperationalStateReconciliationResult:
    """Reconcile one operational snapshot without executing operational actions.

    A stale serviceable asset is marked unknown when a freshness threshold is
    supplied. Conflicting active rental/service evidence is marked
    ``data_conflict`` and never made available.
    """
    if isinstance(snapshot, dict):
        snapshot = OperationalStateSnapshot.model_validate(snapshot)
    if max_asset_state_age_hours is not None:
        if (
            isinstance(max_asset_state_age_hours, bool)
            or not isinstance(max_asset_state_age_hours, (int, float))
            or not float("-inf") < float(max_asset_state_age_hours) < float("inf")
            or max_asset_state_age_hours < 0
        ):
            raise ValueError("max_asset_state_age_hours must be a finite non-negative number or None")

    as_of_utc = snapshot.as_of.astimezone(timezone.utc)
    raw = json.dumps(snapshot.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    input_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    assets_by_id = {x.asset_id: x for x in snapshot.assets}
    active_listings: dict[str, list[ListingSnapshotRecord]] = defaultdict(list)
    for listing in snapshot.listings:
        if listing.is_active:
            active_listings[listing.asset_id].append(listing)

    active_rentals: dict[str, list[RentalSnapshotRecord]] = defaultdict(list)
    invalid_active_rental_assets: set[str] = set()
    current_reservations: dict[str, list[RentalSnapshotRecord]] = defaultdict(list)
    future_reservations: dict[str, list[RentalSnapshotRecord]] = defaultdict(list)
    rental_commitments: dict[str, list[RentalSnapshotRecord]] = defaultdict(list)
    diagnostics: list[ReconciliationDiagnostic] = []

    for rental in snapshot.rentals:
        start = rental.starts_at.astimezone(timezone.utc)
        end = rental.ends_at.astimezone(timezone.utc)
        if rental.status in {"active", "confirmed"} and end > as_of_utc:
            rental_commitments[rental.asset_id].append(rental)
        if rental.status == "active":
            if not (start <= as_of_utc < end):
                invalid_active_rental_assets.add(rental.asset_id)
                diagnostics.append(ReconciliationDiagnostic(
                    severity="error", code="active_rental_outside_interval", entity_type="rental",
                    entity_id=rental.rental_id,
                    message="An active rental does not contain the snapshot as_of timestamp.",
                ))
            active_rentals[rental.asset_id].append(rental)
        elif rental.status == "confirmed":
            if start <= as_of_utc < end:
                current_reservations[rental.asset_id].append(rental)
                diagnostics.append(ReconciliationDiagnostic(
                    severity="warning", code="confirmed_rental_overlaps_as_of", entity_type="rental",
                    entity_id=rental.rental_id,
                    message="A confirmed rental overlaps as_of but is not marked active; manual status reconciliation is required.",
                ))
            elif start > as_of_utc:
                future_reservations[rental.asset_id].append(rental)
            elif end <= as_of_utc:
                diagnostics.append(ReconciliationDiagnostic(
                    severity="warning", code="expired_confirmed_rental", entity_type="rental",
                    entity_id=rental.rental_id,
                    message="A confirmed rental ended before as_of; the source status may be stale.",
                ))

    overlapping_rental_assets: set[str] = set()
    for asset_id, commitments in rental_commitments.items():
        ordered = sorted(commitments, key=lambda x: (x.starts_at.astimezone(timezone.utc), x.rental_id))
        for left_index, left in enumerate(ordered):
            left_end = left.ends_at.astimezone(timezone.utc)
            for right in ordered[left_index + 1:]:
                right_start = right.starts_at.astimezone(timezone.utc)
                if right_start >= left_end:
                    break
                overlapping_rental_assets.add(asset_id)
                diagnostics.append(ReconciliationDiagnostic(
                    severity="error", code="overlapping_rental_intervals", entity_type="asset",
                    entity_id=asset_id,
                    message=f"Rental commitments {left.rental_id} and {right.rental_id} overlap for one physical asset.",
                ))

    open_cases: dict[str, list[OutsourcedRepairCaseSnapshot]] = defaultdict(list)
    awaiting_release_cases: dict[str, list[OutsourcedRepairCaseSnapshot]] = defaultdict(list)
    for case in snapshot.outsourced_repair_cases:
        if case.status in _ACTIVE_SERVICE_STATUSES:
            open_cases[case.asset_id].append(case)
        elif case.status in _AWAITING_RELEASE_STATUSES:
            awaiting_release_cases[case.asset_id].append(case)

    results: list[AssetOperationalState] = []
    as_of_by_id = {x.asset_id: x for x in snapshot.assets}
    for asset_id in sorted(as_of_by_id):
        asset = assets_by_id[asset_id]
        listings = sorted(active_listings.get(asset_id, []), key=lambda x: x.listing_id)
        active = sorted(active_rentals.get(asset_id, []), key=lambda x: x.rental_id)
        reserved = sorted(current_reservations.get(asset_id, []), key=lambda x: x.rental_id)
        future = sorted(future_reservations.get(asset_id, []), key=lambda x: (x.starts_at, x.rental_id))
        cases = sorted(open_cases.get(asset_id, []), key=lambda x: x.service_case_id)
        release_cases = sorted(awaiting_release_cases.get(asset_id, []), key=lambda x: x.service_case_id)

        age_hours = max(0.0, (as_of_utc - asset.state_updated_at.astimezone(timezone.utc)).total_seconds() / 3600)
        stale = max_asset_state_age_hours is not None and age_hours > max_asset_state_age_hours
        reasons: list[str] = []
        conflict = False

        if asset_id in invalid_active_rental_assets:
            conflict = True
            reasons.append("active_rental_timestamp_conflicts_with_snapshot_as_of")
        if asset_id in overlapping_rental_assets:
            conflict = True
            reasons.append("overlapping_rental_commitments_for_one_physical_asset")
        if len(active) > 1:
            conflict = True
            reasons.append("multiple_active_rentals_for_one_physical_asset")
            diagnostics.append(ReconciliationDiagnostic(
                severity="error", code="multiple_active_rentals", entity_type="asset", entity_id=asset_id,
                message="More than one active rental references the same physical asset.",
            ))
        if len(reserved) > 1:
            conflict = True
            reasons.append("multiple_current_reservations_for_one_physical_asset")
            diagnostics.append(ReconciliationDiagnostic(
                severity="error", code="multiple_current_reservations", entity_type="asset", entity_id=asset_id,
                message="More than one current confirmed reservation references the same physical asset.",
            ))
        if cases and release_cases:
            conflict = True
            reasons.append("simultaneous_external_service_and_release_pending_cases")
        if len(cases) + len(release_cases) > 1:
            conflict = True
            reasons.append("multiple_open_service_cases_for_one_physical_asset")
            diagnostics.append(ReconciliationDiagnostic(
                severity="error", code="multiple_open_service_cases", entity_type="asset", entity_id=asset_id,
                message="More than one non-terminal outsourced repair case references the same physical asset.",
            ))
        if (cases or release_cases) and (active or reserved):
            conflict = True
            reasons.append("rental_commitment_overlaps_outsourced_repair")
            diagnostics.append(ReconciliationDiagnostic(
                severity="error", code="rental_repair_overlap", entity_type="asset", entity_id=asset_id,
                message="Rental evidence overlaps an open outsourced repair case.",
            ))
        if reserved and asset.operational_condition == "failed":
            conflict = True
            reasons.append("current_reservation_on_failed_asset")
            diagnostics.append(ReconciliationDiagnostic(
                severity="error", code="reservation_on_failed_asset", entity_type="asset", entity_id=asset_id,
                message="A current confirmed reservation references an asset marked failed.",
            ))
        if asset.operational_condition == "retired" and (active or reserved or future or cases or release_cases):
            conflict = True
            reasons.append("retired_asset_has_open_operational_commitment")
        if stale:
            diagnostics.append(ReconciliationDiagnostic(
                severity="warning", code="stale_asset_state", entity_type="asset", entity_id=asset_id,
                message=f"Asset state is {age_hours:.2f} hours old, exceeding the declared threshold.",
            ))

        if conflict:
            status = "data_conflict"
            reasons.append("manual_reconciliation_required")
        elif asset.operational_condition == "retired":
            status = "retired"
            reasons.append("asset_retired")
        elif cases:
            status = "external_service"
            reasons.append("asset_in_outsourced_service_process")
        elif release_cases:
            status = "awaiting_release"
            reasons.append("repair_returned_but_operational_release_not_confirmed")
        elif active:
            status = "rented"
            reasons.append("active_rental")
            if asset.operational_condition == "failed":
                reasons.append("asset_condition_marked_failed_during_rental")
                diagnostics.append(ReconciliationDiagnostic(
                    severity="warning", code="active_rental_asset_failed", entity_type="asset", entity_id=asset_id,
                    message="The asset is actively rented and its current operational condition is marked failed.",
                ))
        elif asset.operational_condition == "failed":
            status = "failed"
            reasons.append("asset_condition_marked_failed")
        elif asset.operational_condition == "unknown" or stale:
            status = "unknown"
            reasons.append("asset_state_unknown_or_stale")
        elif reserved:
            status = "reserved"
            reasons.append("confirmed_rental_overlaps_as_of")
        else:
            status = "available"

        available = status == "available"
        results.append(AssetOperationalState(
            asset_id=asset.asset_id,
            equipment_category=asset.equipment_category,
            supply_channel=asset.supply_channel,
            owner_id=asset.owner_id,
            zone_id=asset.zone_id,
            effective_status=status,
            available_for_new_rental=available,
            marketplace_exposed=bool(listings),
            active_listing_ids=[x.listing_id for x in listings],
            active_rental_ids=[x.rental_id for x in active],
            current_reservation_ids=[x.rental_id for x in reserved],
            future_reservation_ids=[x.rental_id for x in future],
            open_service_case_ids=[x.service_case_id for x in cases + release_cases],
            contractor_ids=sorted({x.contractor_id for x in cases + release_cases if x.contractor_id}),
            next_reservation_at=future[0].starts_at if future else None,
            state_age_hours=round(age_hours, 6),
            blocked_reasons=reasons,
        ))

    counts = dict(sorted(Counter(x.effective_status for x in results).items()))
    available_count = sum(x.available_for_new_rental for x in results)
    exposed_count = sum(x.marketplace_exposed for x in results)
    severity_order = {"info": 0, "warning": 1, "error": 2}
    diagnostics.sort(key=lambda x: (severity_order[x.severity], x.entity_type, x.entity_id, x.code))
    return OperationalStateReconciliationResult(
        snapshot_id=snapshot.snapshot_id,
        as_of=snapshot.as_of,
        input_hash=input_hash,
        max_asset_state_age_hours=max_asset_state_age_hours,
        asset_count=len(results),
        status_counts=counts,
        available_asset_count=available_count,
        marketplace_exposed_asset_count=exposed_count,
        assets=results,
        diagnostics=diagnostics,
        limitations=[
            "This is a snapshot reconciler, not a live ERP or marketplace integration.",
            "Outsourced repair milestones and costs are observed inputs; MEPO does not assign contractors or schedule repair work.",
            "A returned device remains unavailable until an explicit returned_pending_release state is cleared by an externally verified release update.",
            "Future confirmed rentals are reported but do not change current as_of availability; a planning model must apply their time intervals.",
            "Multiple listings referencing one asset do not multiply physical inventory.",
            "The reconciler does not infer a serviceable condition from a closed repair case.",
        ],
    )
