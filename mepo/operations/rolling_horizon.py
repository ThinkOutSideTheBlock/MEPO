"""MEPO 0.25.2 rolling-horizon state comparison and re-rooting.

This module compares two reconciled operational/inventory snapshots and builds
an immutable planning input from the current snapshot. It does not create
recommendations or execute procurement, inventory, booking, repair, or dispatch
operations.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from mepo.operations.state_reconciliation import (
    AssetOperationalState,
    OperationalStateSnapshot,
    reconcile_operational_state,
)
from mepo.operations.inventory_reconciliation import (
    InventoryPosition,
    InventoryProcurementSnapshot,
    InventoryReconciliationConfig,
    PurchaseOrderLineState,
    reconcile_inventory_procurement,
)
from mepo.schemas import build_run_metadata, stable_payload_hash


ChangeType = Literal["added", "modified", "missing_from_current_snapshot"]
Severity = Literal["info", "warning", "error"]
DiffEntityType = Literal[
    "asset", "inventory_position", "purchase_order_line", "shipment", "goods_receipt"
]
RecommendationStatus = Literal[
    "proposed", "accepted", "executed", "rejected", "superseded", "expired"
]
_ACTIVE_RECOMMENDATION_STATUSES = {"proposed", "accepted"}


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(timezone.utc)


def _json_payload(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _json_payload(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_payload(v) for v in value]
    return value


def _canonical_hash(payload: Any) -> str:
    encoded = json.dumps(
        _json_payload(payload),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return sha256(encoded.encode("utf-8")).hexdigest()


class RollingHorizonSnapshot(BaseModel):
    """One composite point-in-time input, retaining each source's own as_of.

    ``cutoff_at`` is the intended planning cut-off. The asset and inventory
    source snapshots may have different as_of timestamps, but neither may be
    later than the cutoff. Their ages are retained and optionally checked.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    snapshot_id: str = Field(min_length=1)
    cutoff_at: datetime
    operational_state_snapshot: OperationalStateSnapshot
    inventory_procurement_snapshot: InventoryProcurementSnapshot
    max_asset_state_age_hours: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    max_component_age_hours: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    inventory_reconciliation_config: InventoryReconciliationConfig = Field(
        default_factory=InventoryReconciliationConfig
    )

    @field_validator("max_asset_state_age_hours", "max_component_age_hours", mode="before")
    @classmethod
    def reject_boolean_freshness_thresholds(cls, value):
        # Pydantic's normal float coercion accepts bool as 0.0/1.0. Reject it
        # before coercion so freshness thresholds remain numeric-only inputs.
        if isinstance(value, bool):
            raise ValueError("freshness thresholds must be numeric, not boolean")
        return value

    @model_validator(mode="after")
    def validate_snapshot(self):
        if not self.snapshot_id.strip():
            raise ValueError("snapshot_id must be non-blank")
        cutoff = _utc(self.cutoff_at)
        asset_as_of = _utc(self.operational_state_snapshot.as_of)
        inventory_as_of = _utc(self.inventory_procurement_snapshot.as_of)
        if asset_as_of > cutoff:
            raise ValueError("operational source as_of cannot be later than cutoff_at")
        if inventory_as_of > cutoff:
            raise ValueError("inventory source as_of cannot be later than cutoff_at")
        if self.max_asset_state_age_hours is not None:
            value = self.max_asset_state_age_hours
            if isinstance(value, bool) or not float("-inf") < float(value) < float("inf"):
                raise ValueError("max_asset_state_age_hours must be finite and non-negative")
        if self.max_component_age_hours is not None:
            value = self.max_component_age_hours
            if isinstance(value, bool) or not float("-inf") < float(value) < float("inf"):
                raise ValueError("max_component_age_hours must be finite and non-negative")
        return self


class RecommendationRecord(BaseModel):
    """A recommendation supplied by an external planning or decision model.

    The registry observes lifecycle and duplicate candidates. It does not
    generate, approve, reject, or execute recommendations.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    recommendation_id: str = Field(min_length=1)
    originating_run_id: str = Field(min_length=1)
    action_type: str = Field(min_length=1)
    target_entity_type: str = Field(min_length=1)
    target_entity_id: str = Field(min_length=1)
    item_type: str | None = None
    item_id: str | None = None
    location_id: str | None = None
    supplier_id: str | None = None
    quantity_units: StrictInt | None = Field(default=None, gt=0)
    planning_window_start_at: datetime | None = None
    planning_window_end_at: datetime | None = None
    policy_context_hash: str = Field(min_length=1)
    status: RecommendationStatus
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_recommendation(self):
        required = (
            self.recommendation_id,
            self.originating_run_id,
            self.action_type,
            self.target_entity_type,
            self.target_entity_id,
            self.policy_context_hash,
            self.source_note,
        )
        if not all(value.strip() for value in required):
            raise ValueError("recommendation identity, action, policy hash and source note must be non-blank")
        for name in ("item_type", "item_id", "location_id", "supplier_id"):
            value = getattr(self, name)
            if value is not None and not value.strip():
                raise ValueError(f"{name} must be non-blank when supplied")
        start = self.planning_window_start_at
        end = self.planning_window_end_at
        if start is not None:
            _utc(start)
        if end is not None:
            _utc(end)
        if start is not None and end is not None and _utc(end) <= _utc(start):
            raise ValueError("planning_window_end_at must be later than planning_window_start_at")
        return self

    def fingerprint(self) -> str:
        """Hash the economic/action identity, excluding IDs, run and lifecycle status."""
        payload = {
            "action_type": self.action_type,
            "target_entity_type": self.target_entity_type,
            "target_entity_id": self.target_entity_id,
            "item_type": self.item_type,
            "item_id": self.item_id,
            "location_id": self.location_id,
            "supplier_id": self.supplier_id,
            "quantity_units": self.quantity_units,
            "planning_window_start_at": (
                _utc(self.planning_window_start_at).isoformat()
                if self.planning_window_start_at is not None else None
            ),
            "planning_window_end_at": (
                _utc(self.planning_window_end_at).isoformat()
                if self.planning_window_end_at is not None else None
            ),
            "policy_context_hash": self.policy_context_hash,
        }
        return _canonical_hash(payload)


class RollingHorizonStateDiffInput(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    comparison_id: str = Field(min_length=1)
    previous: RollingHorizonSnapshot
    current: RollingHorizonSnapshot
    previous_recommendations: list[RecommendationRecord] = Field(default_factory=list)
    current_recommendations: list[RecommendationRecord] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_comparison(self):
        if not self.comparison_id.strip():
            raise ValueError("comparison_id must be non-blank")
        if _utc(self.current.cutoff_at) <= _utc(self.previous.cutoff_at):
            raise ValueError("current cutoff_at must be later than previous cutoff_at")
        for label, rows in (
            ("previous", self.previous_recommendations),
            ("current", self.current_recommendations),
        ):
            ids = [row.recommendation_id for row in rows]
            if len(ids) != len(set(ids)):
                raise ValueError(f"{label} recommendation IDs must be unique")
        current_run_ids = {row.originating_run_id for row in self.current_recommendations}
        if len(current_run_ids) > 1:
            raise ValueError(
                "current_recommendations must contain records from exactly one originating_run_id"
            )
        return self


class StateFieldDelta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_name: str
    previous_value: Any = None
    current_value: Any = None


class StateChangeRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: DiffEntityType
    entity_key: str
    change_type: ChangeType
    severity: Severity
    material: bool = True
    changed_fields: list[StateFieldDelta] = Field(default_factory=list)
    note: str


class RollingHorizonDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    severity: Severity
    code: str
    entity_type: str
    entity_id: str
    message: str


class RecommendationDuplicateRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fingerprint: str
    match_type: Literal[
        "duplicate_within_current_run",
        "duplicate_across_runs",
        "reissued_after_execution",
    ]
    previous_recommendation_ids: list[str] = Field(default_factory=list)
    current_recommendation_ids: list[str] = Field(default_factory=list)
    message: str


class SourceFreshnessRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot_role: Literal["previous", "current"]
    source_name: Literal["operational_state", "inventory_procurement"]
    snapshot_id: str
    source_as_of: datetime
    cutoff_at: datetime
    age_hours: float
    threshold_hours: float | None
    is_stale: bool


class OpenPurchaseOrderBalance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purchase_order_id: str
    po_line_id: str
    supplier_id: str
    item_id: str
    item_type: str
    destination_location_id: str
    open_to_ship_units: StrictInt = Field(ge=0)
    nominal_delivery_at: datetime
    expected_delivery_at: datetime
    is_delayed: bool
    is_overdue: bool
    procurement_status: str


class ShipmentPipelineRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    po_line_id: str
    shipped_units: StrictInt = Field(ge=0)
    received_units: StrictInt = Field(ge=0)
    lost_units: StrictInt = Field(ge=0)
    returned_units: StrictInt = Field(ge=0)
    in_transit_units: StrictInt = Field(ge=0)
    shipped_at: datetime
    expected_arrival_at: datetime


class ReceiptPipelineRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    receipt_id: str
    shipment_id: str
    received_at: datetime
    accepted_units: StrictInt = Field(ge=0)
    posted_to_inventory_units: StrictInt = Field(ge=0)
    accepted_not_posted_units: StrictInt = Field(ge=0)
    inspection_hold_units: StrictInt = Field(ge=0)


class PlannerAdapterIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: Literal["global", "inventory_position", "purchase_order_line"]
    entity_id: str
    code: str
    message: str


class LegacyPlannerCompatibilityAssessment(BaseModel):
    """Explicit compatibility report; no 0.24 planner model is constructed."""

    model_config = ConfigDict(extra="forbid")

    target_model: str = "MultistageSparePlanningScenario (MEPO 0.24)"
    status: Literal["blocked", "not_assessed"] = "blocked"
    automatic_conversion_performed: bool = False
    issues: list[PlannerAdapterIssue] = Field(default_factory=list)


class ReRootedPlanningInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cutoff_at: datetime
    readiness_status: Literal["ready", "degraded", "blocked"]
    readiness_reasons: list[RollingHorizonDiagnostic] = Field(default_factory=list)
    source_snapshot_ids: dict[str, str]
    source_as_of: dict[str, datetime]
    source_age_hours: dict[str, float]
    source_input_hashes: dict[str, str]
    platform_owned_asset_states: list[AssetOperationalState]
    independent_owner_asset_states: list[AssetOperationalState]
    other_supply_channel_asset_states: list[AssetOperationalState]
    inventory_positions: list[InventoryPosition]
    spare_part_positions: list[InventoryPosition]
    equipment_stock_positions: list[InventoryPosition]
    purchase_order_line_states: list[PurchaseOrderLineState]
    open_purchase_order_balances: list[OpenPurchaseOrderBalance]
    shipment_pipeline: list[ShipmentPipelineRecord]
    receipt_pipeline: list[ReceiptPipelineRecord]
    operational_source_diagnostics: list[dict[str, Any]] = Field(default_factory=list)
    inventory_source_diagnostics: list[dict[str, Any]] = Field(default_factory=list)
    legacy_spare_planner_compatibility: LegacyPlannerCompatibilityAssessment


class RollingHorizonStateDiffResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comparison_id: str
    previous_snapshot_id: str
    current_snapshot_id: str
    previous_cutoff_at: datetime
    current_cutoff_at: datetime
    previous_input_hash: str
    current_input_hash: str
    input_hash: str
    state_changes: list[StateChangeRecord]
    recommendation_duplicates: list[RecommendationDuplicateRecord]
    source_freshness: list[SourceFreshnessRecord]
    diagnostics: list[RollingHorizonDiagnostic]
    re_rooted_planning_input: ReRootedPlanningInput
    limitations: list[str]
    run_metadata: dict[str, Any]


_LIMITATIONS = [
    "This increment compares declared snapshots; it is not a live synchronization service.",
    "The current snapshot is authoritative for re-rooted state; previous quantities are used only for change detection.",
    "A record missing from the current snapshot is reported as missing; it is not inferred to be closed, deleted, retired, received, or completed.",
    "Independent-owner assets remain separate from platform-owned inventory and procurement.",
    "Shipment pipeline, unshipped PO balances, received-but-unposted units, and inspection holds remain separate and are never added to on-hand stock.",
    "Shipment and goods-receipt event records are diffed independently; their absence is not interpreted as a completed or closed event.",
    "Recommendation matching is a duplicate-detection aid; it does not generate, approve, reject, suppress, or execute recommendations.",
    "No booking, payment, stock adjustment, purchase order, dispatch, contractor assignment, or repair action is executed.",
    "The 0.24 multistage spare planner is not automatically populated because its inventory, supplier, demand, order-type, reservation, and arrival-cohort contracts are not fully represented by 0.25.1 snapshots.",
]


def _component_freshness(
    snapshot: RollingHorizonSnapshot,
    *,
    snapshot_role: Literal["previous", "current"],
) -> list[SourceFreshnessRecord]:
    cutoff = _utc(snapshot.cutoff_at)
    rows = []
    for source_name, source_id, source_as_of in (
        (
            "operational_state",
            snapshot.operational_state_snapshot.snapshot_id,
            snapshot.operational_state_snapshot.as_of,
        ),
        (
            "inventory_procurement",
            snapshot.inventory_procurement_snapshot.snapshot_id,
            snapshot.inventory_procurement_snapshot.as_of,
        ),
    ):
        age = max(0.0, (cutoff - _utc(source_as_of)).total_seconds() / 3600.0)
        threshold = snapshot.max_component_age_hours
        rows.append(SourceFreshnessRecord(
            snapshot_role=snapshot_role,
            source_name=source_name,
            snapshot_id=source_id,
            source_as_of=source_as_of,
            cutoff_at=snapshot.cutoff_at,
            age_hours=round(age, 6),
            threshold_hours=threshold,
            is_stale=threshold is not None and age > threshold,
        ))
    return rows


def _result_records_by_key(rows: list[BaseModel], key_fn) -> dict[Any, BaseModel]:
    result: dict[Any, BaseModel] = {}
    for row in rows:
        key = key_fn(row)
        if key in result:
            raise ValueError(f"duplicate reconciled entity key: {key!r}")
        result[key] = row
    return result


def _record_payload(row: BaseModel, *, exclude: set[str] | None = None) -> dict[str, Any]:
    """Return a JSON-compatible payload with timestamps normalized to UTC.

    Comparing serialized timestamp strings directly can create false changes
    when two source feeds express the same instant with different offsets.
    Normalize datetimes before the field-level diff instead.
    """
    def normalize(value: Any) -> Any:
        if isinstance(value, datetime):
            return _utc(value).isoformat().replace("+00:00", "Z")
        if isinstance(value, dict):
            return {str(key): normalize(child) for key, child in value.items()}
        if isinstance(value, (list, tuple)):
            return [normalize(child) for child in value]
        # Str-backed enums serialize as their declared values in JSON mode.
        if hasattr(value, "value") and isinstance(value.value, (str, int, float)):
            return value.value
        return value

    return normalize(row.model_dump(mode="python", exclude=exclude or set()))


def _make_deltas(previous: dict[str, Any], current: dict[str, Any]) -> list[StateFieldDelta]:
    deltas = []
    for field_name in sorted(set(previous) | set(current)):
        old = previous.get(field_name)
        new = current.get(field_name)
        if old != new:
            deltas.append(StateFieldDelta(
                field_name=field_name,
                previous_value=old,
                current_value=new,
            ))
    return deltas


def _change_severity(
    entity_type: str,
    previous: dict[str, Any] | None,
    current: dict[str, Any] | None,
    change_type: ChangeType,
) -> Severity:
    if change_type == "missing_from_current_snapshot":
        return "warning"
    old = previous or {}
    new = current or {}
    # Hard conflicts must retain error severity regardless of whether the
    # entity is new or modified. Do this before the generic added-row branch.
    if entity_type == "asset":
        if new.get("effective_status") == "data_conflict":
            return "error"
    elif entity_type == "inventory_position":
        if int(new.get("over_reserved_units") or 0) > 0:
            return "error"
    elif entity_type == "purchase_order_line":
        if new.get("procurement_status") == "data_conflict":
            return "error"
    if change_type == "added":
        if entity_type in {"asset", "shipment", "goods_receipt"}:
            return "info"
        return "warning"
    if entity_type == "asset":
        if old.get("available_for_new_rental") is True and new.get("available_for_new_rental") is False:
            return "warning"
        return "warning"
    if entity_type == "inventory_position":
        if int(new.get("available_to_allocate_units") or 0) < int(old.get("available_to_allocate_units") or 0):
            return "warning"
        return "warning"
    if entity_type == "purchase_order_line":
        if new.get("is_overdue") is True:
            return "warning"
        return "warning"
    return "warning"


def _diff_entity_collection(
    *,
    entity_type: DiffEntityType,
    previous_rows: list[BaseModel],
    current_rows: list[BaseModel],
    key_fn,
    exclude_fields: set[str] | None = None,
) -> list[StateChangeRecord]:
    previous_by_key = _result_records_by_key(previous_rows, key_fn)
    current_by_key = _result_records_by_key(current_rows, key_fn)
    changes: list[StateChangeRecord] = []
    exclude = exclude_fields or set()
    all_keys = sorted(set(previous_by_key) | set(current_by_key), key=lambda x: str(x))
    for key in all_keys:
        old_row = previous_by_key.get(key)
        new_row = current_by_key.get(key)
        entity_key = (
            json.dumps(list(key), ensure_ascii=False, separators=(",", ":"))
            if isinstance(key, tuple) else str(key)
        )
        if old_row is None:
            current_payload = _record_payload(new_row, exclude=exclude)
            deltas = [
                StateFieldDelta(field_name=name, previous_value=None, current_value=value)
                for name, value in sorted(current_payload.items())
            ]
            change_type: ChangeType = "added"
            changes.append(StateChangeRecord(
                entity_type=entity_type,
                entity_key=entity_key,
                change_type=change_type,
                severity=_change_severity(entity_type, None, current_payload, change_type),
                changed_fields=deltas,
                note="Entity appears in the current reconciled snapshot; no cause is inferred.",
            ))
            continue
        if new_row is None:
            change_type = "missing_from_current_snapshot"
            changes.append(StateChangeRecord(
                entity_type=entity_type,
                entity_key=entity_key,
                change_type=change_type,
                severity=_change_severity(entity_type, _record_payload(old_row, exclude=exclude), None, change_type),
                changed_fields=[],
                note="Entity was present previously but is absent now; absence is not interpreted as closure or deletion.",
            ))
            continue
        old_payload = _record_payload(old_row, exclude=exclude)
        new_payload = _record_payload(new_row, exclude=exclude)
        deltas = _make_deltas(old_payload, new_payload)
        if deltas:
            change_type = "modified"
            changes.append(StateChangeRecord(
                entity_type=entity_type,
                entity_key=entity_key,
                change_type=change_type,
                severity=_change_severity(entity_type, old_payload, new_payload, change_type),
                changed_fields=deltas,
                note="Material reconciled fields changed between source snapshots.",
            ))
    return changes


def _recommendation_duplicates(
    previous_rows: list[RecommendationRecord],
    current_rows: list[RecommendationRecord],
) -> list[RecommendationDuplicateRecord]:
    previous_by_fp: dict[str, list[RecommendationRecord]] = defaultdict(list)
    current_by_fp: dict[str, list[RecommendationRecord]] = defaultdict(list)
    for row in previous_rows:
        previous_by_fp[row.fingerprint()].append(row)
    for row in current_rows:
        current_by_fp[row.fingerprint()].append(row)

    duplicates: list[RecommendationDuplicateRecord] = []
    for fingerprint in sorted(current_by_fp):
        current_active = [
            row for row in current_by_fp[fingerprint]
            if row.status in _ACTIVE_RECOMMENDATION_STATUSES
        ]
        if len(current_active) > 1:
            duplicates.append(RecommendationDuplicateRecord(
                fingerprint=fingerprint,
                match_type="duplicate_within_current_run",
                current_recommendation_ids=sorted(row.recommendation_id for row in current_active),
                message="Multiple active recommendations in the current input have the same action fingerprint.",
            ))

        previous_active = [
            row for row in previous_by_fp.get(fingerprint, [])
            if row.status in _ACTIVE_RECOMMENDATION_STATUSES
        ]
        previous_executed = [
            row for row in previous_by_fp.get(fingerprint, [])
            if row.status == "executed"
        ]
        if current_active and previous_active:
            previous_ids = {row.recommendation_id for row in previous_active}
            current_ids = {row.recommendation_id for row in current_active}
            new_ids = current_ids - previous_ids
            if new_ids:
                duplicates.append(RecommendationDuplicateRecord(
                    fingerprint=fingerprint,
                    match_type="duplicate_across_runs",
                    previous_recommendation_ids=sorted(previous_ids),
                    current_recommendation_ids=sorted(new_ids),
                    message="An active recommendation reappears in the current run under a different recommendation ID.",
                ))
        elif current_active and previous_executed:
            duplicates.append(RecommendationDuplicateRecord(
                fingerprint=fingerprint,
                match_type="reissued_after_execution",
                previous_recommendation_ids=sorted(row.recommendation_id for row in previous_executed),
                current_recommendation_ids=sorted(row.recommendation_id for row in current_active),
                message="The current input contains an action fingerprint previously marked executed; review before acting again.",
            ))
    return duplicates


def _planner_compatibility(
    positions: list[InventoryPosition],
    po_states: list[PurchaseOrderLineState],
) -> LegacyPlannerCompatibilityAssessment:
    issues: list[PlannerAdapterIssue] = [
        PlannerAdapterIssue(
            scope="global", entity_id="scenario",
            code="scenario_tree_not_in_snapshot",
            message="The snapshot pair does not contain the multistage planner's scenario tree or conditional probabilities.",
        ),
        PlannerAdapterIssue(
            scope="global", entity_id="supplier_options",
            code="supplier_economics_not_in_snapshot",
            message="Regular/emergency supplier costs, lead-time distributions, minimums, capacities and fixed costs require a separate sourced planning input.",
        ),
        PlannerAdapterIssue(
            scope="global", entity_id="demand",
            code="maintenance_and_corrective_demand_not_in_snapshot",
            message="The snapshot pair does not provide preventive-maintenance requirements or scenario-indexed corrective demand.",
        ),
    ]
    for row in positions:
        if row.item_type != "spare_part":
            continue
        entity_id = f"{row.item_type}:{row.item_id}:{row.location_id}"
        issues.append(PlannerAdapterIssue(
            scope="inventory_position", entity_id=entity_id,
            code="safety_stock_policy_missing",
            message="0.25.1 inventory reconciliation does not carry the spare planner's required safety_stock_units.",
        ))
        issues.append(PlannerAdapterIssue(
            scope="inventory_position", entity_id=entity_id,
            code="holding_cost_missing",
            message="0.25.1 inventory reconciliation does not carry holding_cost_per_unit_day_toman.",
        ))
        if row.active_reserved_units > 0 or row.over_reserved_units > 0:
            issues.append(PlannerAdapterIssue(
                scope="inventory_position", entity_id=entity_id,
                code="reservations_not_representable_in_legacy_planner",
                message="The 0.24 spare inventory contract has no reserved-stock field; mapping serviceable stock directly would overstate allocatable stock.",
            ))
    for row in po_states:
        has_open_pipeline = (
            row.open_to_ship_units > 0
            or row.in_transit_units > 0
            or row.accepted_not_posted_units > 0
            or row.inspection_hold_units > 0
        )
        if not has_open_pipeline:
            continue
        if row.item_type != "spare_part":
            issues.append(PlannerAdapterIssue(
                scope="purchase_order_line", entity_id=row.po_line_id,
                code="non_spare_item_not_supported",
                message="The legacy multistage spare planner models spare parts, not equipment_stock purchase-order lines.",
            ))
        issues.append(PlannerAdapterIssue(
            scope="purchase_order_line", entity_id=row.po_line_id,
            code="order_type_missing",
            message="The 0.25.1 purchase-order contract does not distinguish regular from emergency orders, but the 0.24 open-order contract requires order_type.",
        ))
        if (
            row.shipped_units > 0
            or row.received_units > 0
            or row.in_transit_units > 0
            or row.accepted_not_posted_units > 0
            or row.inspection_hold_units > 0
        ):
            issues.append(PlannerAdapterIssue(
                scope="purchase_order_line", entity_id=row.po_line_id,
                code="multi_stage_arrival_cohorts_not_representable",
                message="Partial dispatch, multiple shipment ETAs, partial receipts, inspection holds or accepted-not-posted quantities cannot be safely collapsed into the legacy planner's single quantity/single arrival day.",
            ))
    return LegacyPlannerCompatibilityAssessment(
        status="blocked",
        automatic_conversion_performed=False,
        issues=issues,
    )


def _build_pipeline_records(snapshot: InventoryProcurementSnapshot) -> tuple[
    list[ShipmentPipelineRecord], list[ReceiptPipelineRecord]
]:
    receipts_by_shipment: dict[str, list[Any]] = defaultdict(list)
    for receipt in snapshot.goods_receipts:
        receipts_by_shipment[receipt.shipment_id].append(receipt)

    shipment_rows: list[ShipmentPipelineRecord] = []
    for shipment in sorted(snapshot.shipments, key=lambda x: x.shipment_id):
        receipts = receipts_by_shipment.get(shipment.shipment_id, [])
        received = sum(int(row.received_units) for row in receipts)
        in_transit = max(
            0,
            int(shipment.shipped_units)
            - int(shipment.lost_units)
            - int(shipment.returned_units)
            - received,
        )
        if in_transit > 0:
            shipment_rows.append(ShipmentPipelineRecord(
                shipment_id=shipment.shipment_id,
                po_line_id=shipment.po_line_id,
                shipped_units=shipment.shipped_units,
                received_units=received,
                lost_units=shipment.lost_units,
                returned_units=shipment.returned_units,
                in_transit_units=in_transit,
                shipped_at=shipment.shipped_at,
                expected_arrival_at=shipment.expected_arrival_at,
            ))

    receipt_rows: list[ReceiptPipelineRecord] = []
    for receipt in sorted(snapshot.goods_receipts, key=lambda x: x.receipt_id):
        accepted_not_posted = max(
            0, int(receipt.accepted_units) - int(receipt.posted_to_inventory_units)
        )
        if accepted_not_posted > 0 or int(receipt.inspection_hold_units) > 0:
            receipt_rows.append(ReceiptPipelineRecord(
                receipt_id=receipt.receipt_id,
                shipment_id=receipt.shipment_id,
                received_at=receipt.received_at,
                accepted_units=receipt.accepted_units,
                posted_to_inventory_units=receipt.posted_to_inventory_units,
                accepted_not_posted_units=accepted_not_posted,
                inspection_hold_units=receipt.inspection_hold_units,
            ))
    return shipment_rows, receipt_rows


def _collect_readiness_reasons(
    operational_result,
    inventory_result,
    current_freshness: list[SourceFreshnessRecord],
    state_changes: list[StateChangeRecord],
) -> list[RollingHorizonDiagnostic]:
    """Expose the exact source conditions that determine planning readiness."""
    reasons: list[RollingHorizonDiagnostic] = []
    seen: set[tuple[str, str, str]] = set()

    def add(
        severity: Severity,
        code: str,
        entity_type: str,
        entity_id: str,
        message: str,
    ) -> None:
        identity = (code, entity_type, entity_id)
        if identity in seen:
            return
        seen.add(identity)
        reasons.append(RollingHorizonDiagnostic(
            severity=severity,
            code=code,
            entity_type=entity_type,
            entity_id=entity_id,
            message=message,
        ))

    for row in current_freshness:
        if row.is_stale:
            add(
                "warning", "stale_component_snapshot", "source_snapshot", row.snapshot_id,
                f"Current {row.source_name} source is {row.age_hours:.2f} hours old, "
                f"exceeding the declared {row.threshold_hours:.2f}-hour threshold.",
            )

    degraded_operational_codes = {
        "stale_asset_state",
        "confirmed_rental_overlaps_as_of",
        "expired_confirmed_rental",
        "active_rental_asset_failed",
    }
    for row in operational_result.diagnostics:
        if row.severity == "error" or row.code in degraded_operational_codes:
            add(
                row.severity, row.code, row.entity_type, row.entity_id, row.message
            )

    degraded_inventory_codes = {
        "physical_stock_variance",
        "accepted_receipt_not_posted_to_inventory",
    }
    for row in inventory_result.diagnostics:
        if row.severity == "error" or row.code in degraded_inventory_codes:
            add(
                row.severity, row.code, row.entity_type, row.entity_id, row.message
            )

    # Some result-level hard states do not always have a one-to-one diagnostic
    # on the same entity. Add explicit entity-level reasons as a safety net.
    for row in operational_result.assets:
        if row.effective_status == "data_conflict":
            add(
                "error", "asset_data_conflict", "asset", row.asset_id,
                "The reconciled asset has data_conflict status and must not be treated as available.",
            )
        elif row.effective_status == "unknown":
            add(
                "warning", "unknown_asset_state", "asset", row.asset_id,
                "The reconciled asset state is unknown; availability cannot be assumed.",
            )

    for row in inventory_result.inventory_positions:
        if row.over_reserved_units > 0:
            add(
                "error", "inventory_over_reserved", "inventory",
                f"{row.item_type}:{row.item_id}:{row.location_id}",
                f"Active reservations exceed serviceable stock by {row.over_reserved_units} units.",
            )

    for row in inventory_result.purchase_order_line_states:
        if row.procurement_status == "data_conflict":
            add(
                "error", "purchase_order_data_conflict", "purchase_order_line", row.po_line_id,
                "The reconciled purchase-order line has data_conflict status.",
            )

    for row in state_changes:
        if row.change_type == "missing_from_current_snapshot":
            add(
                "warning", "entity_missing_from_current_snapshot", row.entity_type,
                row.entity_key, row.note,
            )

    severity_order = {"info": 0, "warning": 1, "error": 2}
    return sorted(
        reasons,
        key=lambda row: (
            severity_order[row.severity], row.entity_type, row.entity_id, row.code
        ),
    )


def _build_re_rooted_input(
    snapshot: RollingHorizonSnapshot,
    operational_result,
    inventory_result,
    freshness: list[SourceFreshnessRecord],
    state_changes: list[StateChangeRecord],
) -> ReRootedPlanningInput:
    assets = operational_result.assets
    platform_assets = [row for row in assets if row.supply_channel == "platform_owned"]
    independent_assets = [row for row in assets if row.supply_channel == "independent_owner"]
    other_assets = [
        row for row in assets
        if row.supply_channel not in {"platform_owned", "independent_owner"}
    ]

    positions = inventory_result.inventory_positions
    spare_positions = [row for row in positions if row.item_type == "spare_part"]
    equipment_positions = [row for row in positions if row.item_type == "equipment_stock"]

    open_balances = [
        OpenPurchaseOrderBalance(
            purchase_order_id=row.purchase_order_id,
            po_line_id=row.po_line_id,
            supplier_id=row.supplier_id,
            item_id=row.item_id,
            item_type=row.item_type,
            destination_location_id=row.destination_location_id,
            open_to_ship_units=row.open_to_ship_units,
            nominal_delivery_at=row.nominal_delivery_at,
            expected_delivery_at=row.expected_delivery_at,
            is_delayed=row.is_delayed,
            is_overdue=row.is_overdue,
            procurement_status=row.procurement_status,
        )
        for row in inventory_result.purchase_order_line_states
        if row.open_to_ship_units > 0
    ]
    shipment_pipeline, receipt_pipeline = _build_pipeline_records(
        snapshot.inventory_procurement_snapshot
    )
    readiness_reasons = _collect_readiness_reasons(
        operational_result, inventory_result, freshness, state_changes
    )
    has_hard_conflict = any(row.severity == "error" for row in readiness_reasons)
    is_degraded = any(row.severity == "warning" for row in readiness_reasons)
    readiness: Literal["ready", "degraded", "blocked"]
    if has_hard_conflict:
        readiness = "blocked"
    elif is_degraded:
        readiness = "degraded"
    else:
        readiness = "ready"

    return ReRootedPlanningInput(
        cutoff_at=snapshot.cutoff_at,
        readiness_status=readiness,
        readiness_reasons=readiness_reasons,
        source_snapshot_ids={
            "composite": snapshot.snapshot_id,
            "operational_state": operational_result.snapshot_id,
            "inventory_procurement": inventory_result.snapshot_id,
        },
        source_as_of={
            "operational_state": operational_result.as_of,
            "inventory_procurement": inventory_result.as_of,
        },
        source_age_hours={row.source_name: row.age_hours for row in freshness},
        source_input_hashes={
            "operational_state": operational_result.input_hash,
            "inventory_procurement": inventory_result.input_hash,
            "inventory_config": inventory_result.config_hash,
        },
        platform_owned_asset_states=platform_assets,
        independent_owner_asset_states=independent_assets,
        other_supply_channel_asset_states=other_assets,
        inventory_positions=positions,
        spare_part_positions=spare_positions,
        equipment_stock_positions=equipment_positions,
        purchase_order_line_states=inventory_result.purchase_order_line_states,
        open_purchase_order_balances=open_balances,
        shipment_pipeline=shipment_pipeline,
        receipt_pipeline=receipt_pipeline,
        operational_source_diagnostics=[
            row.model_dump(mode="json") for row in operational_result.diagnostics
        ],
        inventory_source_diagnostics=[
            row.model_dump(mode="json") for row in inventory_result.diagnostics
        ],
        legacy_spare_planner_compatibility=_planner_compatibility(
            positions, inventory_result.purchase_order_line_states
        ),
    )


def compare_rolling_horizon_states(
    comparison: RollingHorizonStateDiffInput | dict[str, Any],
) -> RollingHorizonStateDiffResult:
    """Reconcile two composite snapshots, compare them, and re-root on current.

    This function is deterministic for the supplied input. The previous
    snapshot is used only for deltas and recommendation history. All planning
    positions and pipeline quantities are drawn from the current snapshot.
    """
    if isinstance(comparison, dict):
        comparison = RollingHorizonStateDiffInput.model_validate(comparison)

    previous = comparison.previous
    current = comparison.current
    previous_operational = reconcile_operational_state(
        previous.operational_state_snapshot,
        max_asset_state_age_hours=previous.max_asset_state_age_hours,
    )
    current_operational = reconcile_operational_state(
        current.operational_state_snapshot,
        max_asset_state_age_hours=current.max_asset_state_age_hours,
    )
    previous_inventory = reconcile_inventory_procurement(
        previous.inventory_procurement_snapshot,
        config=previous.inventory_reconciliation_config,
    )
    current_inventory = reconcile_inventory_procurement(
        current.inventory_procurement_snapshot,
        config=current.inventory_reconciliation_config,
    )

    changes: list[StateChangeRecord] = []
    changes.extend(_diff_entity_collection(
        entity_type="asset",
        previous_rows=previous_operational.assets,
        current_rows=current_operational.assets,
        key_fn=lambda row: row.asset_id,
        # Age necessarily grows between snapshots and is not an operational change.
        exclude_fields={"state_age_hours"},
    ))
    changes.extend(_diff_entity_collection(
        entity_type="inventory_position",
        previous_rows=previous_inventory.inventory_positions,
        current_rows=current_inventory.inventory_positions,
        key_fn=lambda row: (row.item_type, row.item_id, row.location_id),
    ))
    changes.extend(_diff_entity_collection(
        entity_type="purchase_order_line",
        previous_rows=previous_inventory.purchase_order_line_states,
        current_rows=current_inventory.purchase_order_line_states,
        key_fn=lambda row: row.po_line_id,
    ))
    changes.extend(_diff_entity_collection(
        entity_type="shipment",
        previous_rows=previous.inventory_procurement_snapshot.shipments,
        current_rows=current.inventory_procurement_snapshot.shipments,
        key_fn=lambda row: row.shipment_id,
    ))
    changes.extend(_diff_entity_collection(
        entity_type="goods_receipt",
        previous_rows=previous.inventory_procurement_snapshot.goods_receipts,
        current_rows=current.inventory_procurement_snapshot.goods_receipts,
        key_fn=lambda row: row.receipt_id,
    ))
    changes.sort(key=lambda row: (row.entity_type, row.entity_key, row.change_type))

    recommendation_duplicates = _recommendation_duplicates(
        comparison.previous_recommendations,
        comparison.current_recommendations,
    )
    recommendation_duplicates.sort(key=lambda row: (row.fingerprint, row.match_type))

    previous_freshness = _component_freshness(previous, snapshot_role="previous")
    current_freshness = _component_freshness(current, snapshot_role="current")
    freshness = previous_freshness + current_freshness
    diagnostics: list[RollingHorizonDiagnostic] = []
    for row in freshness:
        if row.is_stale:
            diagnostics.append(RollingHorizonDiagnostic(
                severity="warning",
                code="stale_component_snapshot",
                entity_type="source_snapshot",
                entity_id=row.snapshot_id,
                message=(
                    f"{row.snapshot_role} {row.source_name} source is {row.age_hours:.2f} hours old, "
                    f"exceeding the declared {row.threshold_hours:.2f}-hour threshold."
                ),
            ))
    for row in changes:
        if row.change_type == "missing_from_current_snapshot":
            diagnostics.append(RollingHorizonDiagnostic(
                severity="warning",
                code="entity_missing_from_current_snapshot",
                entity_type=row.entity_type,
                entity_id=row.entity_key,
                message=row.note,
            ))
        elif row.severity == "error":
            diagnostics.append(RollingHorizonDiagnostic(
                severity="error",
                code="material_state_conflict",
                entity_type=row.entity_type,
                entity_id=row.entity_key,
                message=row.note,
            ))
    for row in recommendation_duplicates:
        severity: Severity = "warning"
        diagnostics.append(RollingHorizonDiagnostic(
            severity=severity,
            code=row.match_type,
            entity_type="recommendation",
            entity_id=",".join(row.current_recommendation_ids),
            message=row.message,
        ))

    planning_input = _build_re_rooted_input(
        current,
        current_operational,
        current_inventory,
        current_freshness,
        changes,
    )
    existing_diagnostic_keys = {
        (row.code, row.entity_type, row.entity_id) for row in diagnostics
    }
    for reason in planning_input.readiness_reasons:
        key = (reason.code, reason.entity_type, reason.entity_id)
        if key not in existing_diagnostic_keys:
            diagnostics.append(reason)
            existing_diagnostic_keys.add(key)
    previous_payload = {
        "snapshot": previous.model_dump(mode="json"),
        "operational_result_hash": previous_operational.input_hash,
        "inventory_result_hash": previous_inventory.input_hash,
        "inventory_config_hash": previous_inventory.config_hash,
        "recommendations": [row.model_dump(mode="json") for row in comparison.previous_recommendations],
    }
    current_payload = {
        "snapshot": current.model_dump(mode="json"),
        "operational_result_hash": current_operational.input_hash,
        "inventory_result_hash": current_inventory.input_hash,
        "inventory_config_hash": current_inventory.config_hash,
        "recommendations": [row.model_dump(mode="json") for row in comparison.current_recommendations],
    }
    previous_hash = stable_payload_hash(previous_payload)
    current_hash = stable_payload_hash(current_payload)
    input_payload = comparison.model_dump(mode="json")
    config_payload = {
        "model_version": "0.25.2",
        "asset_state_age_policy": {
            "previous": previous.max_asset_state_age_hours,
            "current": current.max_asset_state_age_hours,
        },
        "component_freshness_policy": {
            "previous": previous.max_component_age_hours,
            "current": current.max_component_age_hours,
        },
    }
    input_hash = stable_payload_hash(input_payload)
    run_metadata_object = build_run_metadata(
        model_name="rolling_horizon_state_diff_and_rerooting",
        optimality_scope=(
            "Deterministic comparison of two declared operational/inventory snapshots "
            "and construction of a current-state planning input; no operational action is executed."
        ),
        assumptions=[
            "Each physical asset is reconciled independently by the operational-state reconciler.",
            "Platform inventory positions and procurement lines are reconciled independently by the inventory/procurement reconciler.",
            "The current composite snapshot is authoritative for re-rooted quantities; previous quantities are used only for comparison.",
            "Asset state_age_hours changes caused solely by elapsed time are excluded from material state diffs.",
            "Shipment and goods-receipt records are diffed by their stable event IDs, including ETA and receipt-disposition changes.",
            "Recommendation fingerprints include action, target, item, location, supplier, quantity, planning window and policy-context hash.",
            "All current recommendation records in one comparison belong to one originating run.",
        ],
        limitations=_LIMITATIONS,
        input_payload=input_payload,
        config_payload=config_payload,
        termination_status="completed",
        model_version="0.25.2",
        input_contract_version="0.25.2",
    )
    run_metadata = _json_payload(run_metadata_object)
    if not isinstance(run_metadata, dict):
        raise TypeError("build_run_metadata must return a mapping or Pydantic model")
    return RollingHorizonStateDiffResult(
        comparison_id=comparison.comparison_id,
        previous_snapshot_id=previous.snapshot_id,
        current_snapshot_id=current.snapshot_id,
        previous_cutoff_at=previous.cutoff_at,
        current_cutoff_at=current.cutoff_at,
        previous_input_hash=previous_hash,
        current_input_hash=current_hash,
        input_hash=input_hash,
        state_changes=changes,
        recommendation_duplicates=recommendation_duplicates,
        source_freshness=freshness,
        diagnostics=sorted(
            diagnostics,
            key=lambda row: (
                {"info": 0, "warning": 1, "error": 2}[row.severity],
                row.entity_type,
                row.entity_id,
                row.code,
            ),
        ),
        re_rooted_planning_input=planning_input,
        limitations=list(_LIMITATIONS),
        run_metadata=run_metadata,
    )
