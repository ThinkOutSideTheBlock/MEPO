"""Snapshot-based reconciliation of platform-controlled inventory and procurement.

This module reconciles warehouse balances, active reservations, purchase-order
lines, dispatched shipments, and goods receipts. It is an analytical state
reconciler: it does not adjust stock, approve receipts, issue/cancel purchase
orders, make payments, or execute warehouse actions.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictInt, model_validator

from mepo.schemas import build_run_metadata, stable_payload_hash


class InventoryContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


def _reject_boolean_numeric(value):
    if isinstance(value, bool):
        raise ValueError("boolean values are not valid numeric inputs")
    return value


def _non_blank(value: str, field_name: str) -> None:
    if not value.strip():
        raise ValueError(f"{field_name} must not be blank")


def _require_aware(value: datetime | None, field_name: str) -> None:
    if value is not None and (value.tzinfo is None or value.utcoffset() is None):
        raise ValueError(f"{field_name} must be timezone-aware")


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


class InventoryBalanceRecord(InventoryContract):
    """One item/SKU balance at one warehouse location.

    ``equipment_stock`` is equipment procured by the platform but not yet
    registered as an operational physical asset. Registered serialized assets
    remain exclusively in the asset operational-state domain (0.25.0).
    """

    item_id: str = Field(min_length=1)
    item_type: Literal["spare_part", "equipment_stock"]
    location_id: str = Field(min_length=1)
    book_on_hand_units: StrictInt = Field(ge=0)
    serviceable_units: StrictInt = Field(ge=0)
    quarantined_units: StrictInt = Field(ge=0)
    damaged_units: StrictInt = Field(ge=0)
    inspection_hold_units: StrictInt = Field(ge=0)
    counted_at: datetime
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_balance(self):
        for name in ("item_id", "location_id", "source_note"):
            _non_blank(getattr(self, name), name)
        _require_aware(self.counted_at, "counted_at")
        return self

    @property
    def physical_count_units(self) -> int:
        return (
            self.serviceable_units + self.quarantined_units + self.damaged_units
            + self.inspection_hold_units
        )


class StockReservationRecord(InventoryContract):
    reservation_id: str = Field(min_length=1)
    item_id: str = Field(min_length=1)
    item_type: Literal["spare_part", "equipment_stock"]
    location_id: str = Field(min_length=1)
    quantity_units: StrictInt = Field(gt=0)
    status: Literal["active", "released", "fulfilled", "cancelled"]
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_reservation(self):
        for name in ("reservation_id", "item_id", "location_id", "source_note"):
            _non_blank(getattr(self, name), name)
        return self


class PurchaseOrderLineRecord(InventoryContract):
    """Current cumulative state of one platform-controlled PO line.

    ``cancelled_units`` and ``failed_units`` apply only to quantities not
    dispatched. Dispatched quantities are represented by ShipmentRecord rows.
    Expected delivery dates describe the still-undispatched balance; shipments
    carry their own expected-arrival dates.
    """

    purchase_order_id: str = Field(min_length=1)
    po_line_id: str = Field(min_length=1)
    supplier_id: str = Field(min_length=1)
    item_id: str = Field(min_length=1)
    item_type: Literal["spare_part", "equipment_stock"]
    destination_location_id: str = Field(min_length=1)
    ordered_units: StrictInt = Field(gt=0)
    cancelled_units: StrictInt = Field(default=0, ge=0)
    failed_units: StrictInt = Field(default=0, ge=0)
    ordered_at: datetime
    nominal_delivery_at: datetime
    expected_delivery_at: datetime
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_po_line(self):
        for name in (
            "purchase_order_id", "po_line_id", "supplier_id", "item_id",
            "destination_location_id", "source_note",
        ):
            _non_blank(getattr(self, name), name)
        for name in ("ordered_at", "nominal_delivery_at", "expected_delivery_at"):
            _require_aware(getattr(self, name), name)
        if self.cancelled_units + self.failed_units > self.ordered_units:
            raise ValueError("cancelled_units plus failed_units cannot exceed ordered_units")
        if _utc(self.nominal_delivery_at) < _utc(self.ordered_at):
            raise ValueError("nominal_delivery_at must not be earlier than ordered_at")
        if _utc(self.expected_delivery_at) < _utc(self.ordered_at):
            raise ValueError("expected_delivery_at must not be earlier than ordered_at")
        return self


class ShipmentRecord(InventoryContract):
    """A dispatched shipment against one PO line."""

    shipment_id: str = Field(min_length=1)
    po_line_id: str = Field(min_length=1)
    shipped_units: StrictInt = Field(gt=0)
    lost_units: StrictInt = Field(default=0, ge=0)
    returned_units: StrictInt = Field(default=0, ge=0)
    shipped_at: datetime
    expected_arrival_at: datetime
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_shipment(self):
        for name in ("shipment_id", "po_line_id", "source_note"):
            _non_blank(getattr(self, name), name)
        _require_aware(self.shipped_at, "shipped_at")
        _require_aware(self.expected_arrival_at, "expected_arrival_at")
        if _utc(self.expected_arrival_at) < _utc(self.shipped_at):
            raise ValueError("expected_arrival_at must not be earlier than shipped_at")
        if self.lost_units + self.returned_units > self.shipped_units:
            raise ValueError("lost_units plus returned_units cannot exceed shipped_units")
        return self


class GoodsReceiptRecord(InventoryContract):
    """One receipt event; quantities are partitioned by disposition."""

    receipt_id: str = Field(min_length=1)
    shipment_id: str = Field(min_length=1)
    received_at: datetime
    received_units: StrictInt = Field(gt=0)
    accepted_units: StrictInt = Field(default=0, ge=0)
    rejected_units: StrictInt = Field(default=0, ge=0)
    inspection_hold_units: StrictInt = Field(default=0, ge=0)
    posted_to_inventory_units: StrictInt = Field(default=0, ge=0)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_receipt(self):
        for name in ("receipt_id", "shipment_id", "source_note"):
            _non_blank(getattr(self, name), name)
        _require_aware(self.received_at, "received_at")
        if self.accepted_units + self.rejected_units + self.inspection_hold_units != self.received_units:
            raise ValueError(
                "accepted_units + rejected_units + inspection_hold_units must equal received_units"
            )
        if self.posted_to_inventory_units > self.accepted_units:
            raise ValueError("posted_to_inventory_units cannot exceed accepted_units")
        return self


class InventoryProcurementSnapshot(InventoryContract):
    snapshot_id: str = Field(min_length=1)
    as_of: datetime
    inventory_balances: list[InventoryBalanceRecord] = Field(min_length=1)
    reservations: list[StockReservationRecord] = Field(default_factory=list)
    purchase_order_lines: list[PurchaseOrderLineRecord] = Field(default_factory=list)
    shipments: list[ShipmentRecord] = Field(default_factory=list)
    goods_receipts: list[GoodsReceiptRecord] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_snapshot(self):
        _non_blank(self.snapshot_id, "snapshot_id")
        _require_aware(self.as_of, "as_of")
        as_of = _utc(self.as_of)

        balance_keys = [(x.item_type, x.item_id, x.location_id) for x in self.inventory_balances]
        if len(balance_keys) != len(set(balance_keys)):
            raise ValueError("inventory must contain one row per item_type/item_id/location_id")
        balance_set = set(balance_keys)

        for row in self.inventory_balances:
            if _utc(row.counted_at) > as_of:
                raise ValueError(f"inventory balance {row.item_id} counted_at must not be after snapshot as_of")

        for label, values in (
            ("reservation_id", [x.reservation_id for x in self.reservations]),
            ("po_line_id", [x.po_line_id for x in self.purchase_order_lines]),
            ("shipment_id", [x.shipment_id for x in self.shipments]),
            ("receipt_id", [x.receipt_id for x in self.goods_receipts]),
        ):
            duplicates = sorted(k for k, v in Counter(values).items() if v > 1)
            if duplicates:
                raise ValueError(f"duplicate {label} values: {duplicates}")

        for row in self.reservations:
            if (row.item_type, row.item_id, row.location_id) not in balance_set:
                raise ValueError(f"reservation {row.reservation_id} references unknown inventory item/location")

        po_by_id = {x.po_line_id: x for x in self.purchase_order_lines}
        po_ids = set(po_by_id)
        for row in self.purchase_order_lines:
            if (row.item_type, row.item_id, row.destination_location_id) not in balance_set:
                raise ValueError(f"PO line {row.po_line_id} references unknown inventory item/location")
            if _utc(row.ordered_at) > as_of:
                raise ValueError(f"PO line {row.po_line_id} ordered_at must not be after snapshot as_of")

        shipment_by_id = {x.shipment_id: x for x in self.shipments}
        for row in self.shipments:
            if row.po_line_id not in po_ids:
                raise ValueError(f"shipment {row.shipment_id} references unknown PO line {row.po_line_id}")
            if _utc(row.shipped_at) > as_of:
                raise ValueError(f"shipment {row.shipment_id} shipped_at must not be after snapshot as_of")

        for row in self.goods_receipts:
            shipment = shipment_by_id.get(row.shipment_id)
            if shipment is None:
                raise ValueError(f"receipt {row.receipt_id} references unknown shipment {row.shipment_id}")
            if _utc(row.received_at) > as_of:
                raise ValueError(f"receipt {row.receipt_id} received_at must not be after snapshot as_of")
            if _utc(row.received_at) < _utc(shipment.shipped_at):
                raise ValueError(f"receipt {row.receipt_id} cannot precede shipment {row.shipment_id}")
        return self


class InventoryReconciliationConfig(InventoryContract):
    count_variance_tolerance_units: StrictInt = Field(default=0, ge=0)
    overdue_grace_hours: Annotated[
        float,
        BeforeValidator(_reject_boolean_numeric),
    ] = Field(default=0.0, ge=0, allow_inf_nan=False)


class InventoryPosition(InventoryContract):
    item_id: str
    item_type: Literal["spare_part", "equipment_stock"]
    location_id: str
    book_on_hand_units: int
    physical_count_units: int
    stock_variance_units: int
    serviceable_units: int
    quarantined_units: int
    damaged_units: int
    inspection_hold_units: int
    active_reserved_units: int
    available_to_allocate_units: int
    over_reserved_units: int


class PurchaseOrderLineState(InventoryContract):
    purchase_order_id: str
    po_line_id: str
    supplier_id: str
    item_id: str
    item_type: Literal["spare_part", "equipment_stock"]
    destination_location_id: str
    ordered_units: int
    cancelled_units: int
    supplier_failed_units: int
    shipped_units: int
    received_units: int
    accepted_units: int
    rejected_units: int
    inspection_hold_units: int
    posted_to_inventory_units: int
    accepted_not_posted_units: int
    lost_units: int
    returned_units: int
    open_to_ship_units: int
    in_transit_units: int
    over_shipped_units: int
    over_received_units: int
    procurement_status: Literal[
        "pending", "delayed", "failed", "cancelled", "partially_fulfilled",
        "in_transit", "pending_inspection", "completed", "data_conflict",
    ]
    nominal_delivery_at: datetime
    expected_delivery_at: datetime
    is_delayed: bool
    is_overdue: bool


class InventoryProcurementDiagnostic(InventoryContract):
    severity: Literal["info", "warning", "error"]
    code: str
    entity_type: Literal["inventory", "reservation", "purchase_order_line", "shipment", "goods_receipt", "snapshot"]
    entity_id: str
    message: str


class InventoryProcurementReconciliationResult(InventoryContract):
    snapshot_id: str
    as_of: datetime
    input_hash: str
    config_hash: str
    inventory_item_count: int
    purchase_order_line_count: int
    summary_counts: dict[str, int]
    inventory_positions: list[InventoryPosition]
    purchase_order_line_states: list[PurchaseOrderLineState]
    diagnostics: list[InventoryProcurementDiagnostic]
    limitations: list[str]
    run_metadata: dict


def reconcile_inventory_procurement(
    snapshot: InventoryProcurementSnapshot | dict,
    *,
    config: InventoryReconciliationConfig | dict | None = None,
) -> InventoryProcurementReconciliationResult:
    """Reconcile one inventory/procurement snapshot without mutating source state."""
    if isinstance(snapshot, dict):
        snapshot = InventoryProcurementSnapshot.model_validate(snapshot)
    if config is None:
        config = InventoryReconciliationConfig()
    elif isinstance(config, dict):
        config = InventoryReconciliationConfig.model_validate(config)

    input_payload = snapshot.model_dump(mode="json")
    config_payload = config.model_dump(mode="json")
    input_hash = stable_payload_hash(input_payload)
    config_hash = stable_payload_hash(config_payload)
    as_of = _utc(snapshot.as_of)
    grace_seconds = float(config.overdue_grace_hours) * 3600.0

    reservations_by_key: dict[tuple[str, str, str], int] = defaultdict(int)
    for row in snapshot.reservations:
        if row.status == "active":
            reservations_by_key[(row.item_type, row.item_id, row.location_id)] += int(row.quantity_units)

    positions: list[InventoryPosition] = []
    diagnostics: list[InventoryProcurementDiagnostic] = []
    inventory_by_key = {
        (x.item_type, x.item_id, x.location_id): x for x in snapshot.inventory_balances
    }
    for key in sorted(inventory_by_key):
        row = inventory_by_key[key]
        reserved = reservations_by_key.get(key, 0)
        physical = row.physical_count_units
        variance = physical - int(row.book_on_hand_units)
        over_reserved = max(0, reserved - int(row.serviceable_units))
        available = max(0, int(row.serviceable_units) - reserved)
        positions.append(InventoryPosition(
            item_id=row.item_id, item_type=row.item_type, location_id=row.location_id,
            book_on_hand_units=row.book_on_hand_units, physical_count_units=physical,
            stock_variance_units=variance, serviceable_units=row.serviceable_units,
            quarantined_units=row.quarantined_units, damaged_units=row.damaged_units,
            inspection_hold_units=row.inspection_hold_units, active_reserved_units=reserved,
            available_to_allocate_units=available, over_reserved_units=over_reserved,
        ))
        if abs(variance) > config.count_variance_tolerance_units:
            diagnostics.append(InventoryProcurementDiagnostic(
                severity="warning", code="physical_stock_variance", entity_type="inventory",
                entity_id=f"{row.item_type}:{row.item_id}:{row.location_id}",
                message=(f"Physical count differs from book balance by {variance} units "
                         f"(physical={physical}, book={row.book_on_hand_units}). No automatic adjustment was made."),
            ))
        if over_reserved > 0:
            diagnostics.append(InventoryProcurementDiagnostic(
                severity="error", code="over_reserved_stock", entity_type="inventory",
                entity_id=f"{row.item_type}:{row.item_id}:{row.location_id}",
                message=(f"Active reservations exceed serviceable stock by {over_reserved} units; "
                         "available_to_allocate_units is floored at zero."),
            ))

    shipments_by_po: dict[str, list[ShipmentRecord]] = defaultdict(list)
    for row in snapshot.shipments:
        shipments_by_po[row.po_line_id].append(row)
    receipts_by_shipment: dict[str, list[GoodsReceiptRecord]] = defaultdict(list)
    for row in snapshot.goods_receipts:
        receipts_by_shipment[row.shipment_id].append(row)

    line_states: list[PurchaseOrderLineState] = []
    for po in sorted(snapshot.purchase_order_lines, key=lambda x: x.po_line_id):
        shipments = shipments_by_po.get(po.po_line_id, [])
        shipped = sum(int(x.shipped_units) for x in shipments)
        received = accepted = rejected = inspection = posted = lost = returned = in_transit = 0
        shipment_over_received = 0
        for shipment in shipments:
            receipts = receipts_by_shipment.get(shipment.shipment_id, [])
            receipt_qty = sum(int(x.received_units) for x in receipts)
            receipt_accepted = sum(int(x.accepted_units) for x in receipts)
            receipt_rejected = sum(int(x.rejected_units) for x in receipts)
            receipt_inspection = sum(int(x.inspection_hold_units) for x in receipts)
            receipt_posted = sum(int(x.posted_to_inventory_units) for x in receipts)
            shipment_disposed = int(shipment.lost_units) + int(shipment.returned_units)
            shipment_available_for_receipt = max(0, int(shipment.shipped_units) - shipment_disposed)
            over_received = max(0, receipt_qty - shipment_available_for_receipt)
            shipment_over_received += over_received
            received += receipt_qty
            accepted += receipt_accepted
            rejected += receipt_rejected
            inspection += receipt_inspection
            posted += receipt_posted
            lost += int(shipment.lost_units)
            returned += int(shipment.returned_units)
            in_transit += max(0, int(shipment.shipped_units) - shipment_disposed - receipt_qty)
            if over_received:
                diagnostics.append(InventoryProcurementDiagnostic(
                    severity="error", code="receipt_exceeds_shipped_quantity", entity_type="shipment",
                    entity_id=shipment.shipment_id,
                    message=(f"Goods receipts exceed the shipment quantity available for receipt by "
                             f"{over_received} units."),
                ))
            if shipment_disposed > shipment.shipped_units:
                diagnostics.append(InventoryProcurementDiagnostic(
                    severity="error", code="shipment_disposition_exceeds_shipped", entity_type="shipment",
                    entity_id=shipment.shipment_id,
                    message="Lost and returned quantities exceed the dispatched shipment quantity.",
                ))
            shipment_in_transit = max(0, int(shipment.shipped_units) - shipment_disposed - receipt_qty)
            if shipment_in_transit > 0 and _utc(shipment.expected_arrival_at).timestamp() + grace_seconds < as_of.timestamp():
                diagnostics.append(InventoryProcurementDiagnostic(
                    severity="warning", code="overdue_shipment", entity_type="shipment",
                    entity_id=shipment.shipment_id,
                    message=(f"Shipment remains in transit {shipment_in_transit} units after its expected arrival."),
                ))

        over_shipped = max(0, shipped + int(po.cancelled_units) + int(po.failed_units) - int(po.ordered_units))
        open_to_ship = max(
            0, int(po.ordered_units) - int(po.cancelled_units) - int(po.failed_units) - shipped
        )
        over_received_line = shipment_over_received
        accepted_not_posted = max(0, accepted - posted)
        is_delayed = _utc(po.expected_delivery_at) > _utc(po.nominal_delivery_at)
        is_overdue = (
            open_to_ship > 0
            and _utc(po.expected_delivery_at).timestamp() + grace_seconds < as_of.timestamp()
        )

        if over_shipped:
            status = "data_conflict"
            diagnostics.append(InventoryProcurementDiagnostic(
                severity="error", code="shipment_exceeds_open_order", entity_type="purchase_order_line",
                entity_id=po.po_line_id,
                message=(f"Dispatched, cancelled and failed quantities exceed ordered quantity by "
                         f"{over_shipped} units."),
            ))
        elif over_received_line:
            status = "data_conflict"
        elif open_to_ship > 0 and is_delayed:
            status = "delayed"
        elif open_to_ship > 0 and shipped > 0:
            status = "partially_fulfilled"
        elif open_to_ship > 0:
            status = "pending"
        elif in_transit > 0:
            status = "in_transit"
        elif inspection > 0:
            status = "pending_inspection"
        elif int(po.failed_units) > 0:
            status = "failed"
        elif int(po.cancelled_units) > 0:
            status = "cancelled"
        elif shipped > 0 or received > 0:
            status = "completed"
        else:
            status = "cancelled"

        if open_to_ship > 0 and is_delayed:
            diagnostics.append(InventoryProcurementDiagnostic(
                severity="warning", code="delayed_purchase_order", entity_type="purchase_order_line",
                entity_id=po.po_line_id,
                message="The expected delivery date is later than the nominal delivery date for the unshipped balance.",
            ))
        if po.failed_units > 0:
            diagnostics.append(InventoryProcurementDiagnostic(
                severity="warning", code="supplier_failed_open_order_quantity",
                entity_type="purchase_order_line", entity_id=po.po_line_id,
                message=f"Supplier-reported failed quantity is {po.failed_units} units; it is excluded from expected receipts.",
            ))
        if is_overdue:
            diagnostics.append(InventoryProcurementDiagnostic(
                severity="warning", code="overdue_purchase_order", entity_type="purchase_order_line",
                entity_id=po.po_line_id,
                message=f"Unshipped open balance of {open_to_ship} units is past its expected delivery date.",
            ))
        if accepted_not_posted > 0:
            diagnostics.append(InventoryProcurementDiagnostic(
                severity="warning", code="accepted_receipt_not_posted_to_inventory",
                entity_type="purchase_order_line", entity_id=po.po_line_id,
                message=(f"{accepted_not_posted} accepted units are not marked as posted to inventory. "
                         "They are not added to the physical stock balance by this reconciler."),
            ))

        line_states.append(PurchaseOrderLineState(
            purchase_order_id=po.purchase_order_id, po_line_id=po.po_line_id,
            supplier_id=po.supplier_id, item_id=po.item_id, item_type=po.item_type,
            destination_location_id=po.destination_location_id, ordered_units=po.ordered_units,
            cancelled_units=po.cancelled_units, supplier_failed_units=po.failed_units,
            shipped_units=shipped, received_units=received, accepted_units=accepted,
            rejected_units=rejected, inspection_hold_units=inspection,
            posted_to_inventory_units=posted, accepted_not_posted_units=accepted_not_posted,
            lost_units=lost, returned_units=returned, open_to_ship_units=open_to_ship,
            in_transit_units=in_transit, over_shipped_units=over_shipped,
            over_received_units=over_received_line, procurement_status=status,
            nominal_delivery_at=po.nominal_delivery_at, expected_delivery_at=po.expected_delivery_at,
            is_delayed=is_delayed, is_overdue=is_overdue,
        ))

    counts = dict(sorted(Counter(x.procurement_status for x in line_states).items()))
    severity_order = {"info": 0, "warning": 1, "error": 2}
    diagnostics.sort(key=lambda x: (severity_order[x.severity], x.entity_type, x.entity_id, x.code))
    limitations = [
        "This is a snapshot reconciler, not a live WMS, ERP, supplier portal, or accounting integration.",
        "Only inventory and procurement under platform responsibility belong in this snapshot; independent-owner stock is out of scope.",
        "Equipment already registered as an operational physical asset must not also be represented as equipment_stock inventory.",
        "Physical stock variances and over-reservations are reported; the reconciler does not adjust stock or reservations.",
        "Goods receipts are reconciled to shipments; accepted receipts are not automatically added to book or physical inventory.",
        "Historical purchase costs are not recalculated, paid, reversed, or charged by this reconciler.",
        "The result is not automatically converted into a multistage planning input; rolling-horizon adaptation is a separate increment.",
    ]
    run_metadata = build_run_metadata(
        model_name="inventory_procurement_state_reconciliation",
        optimality_scope="Deterministic reconciliation of one declared inventory and procurement snapshot; no operational decisions are executed.",
        assumptions=[
            "Inventory balances are platform-controlled and keyed by item type, item ID, and location.",
            "Each receipt partitions received units into accepted, rejected, and inspection-hold quantities.",
            "Reservation quantities with status active are the only quantities deducted from serviceable stock.",
            "Shipment quantities represent dispatched goods; undelivered goods are not physical on-hand inventory.",
        ],
        limitations=limitations,
        input_payload=input_payload,
        config_payload=config_payload,
        termination_status="completed",
        model_version="0.25.1",
        input_contract_version="0.25.1",
    )
    return InventoryProcurementReconciliationResult(
        snapshot_id=snapshot.snapshot_id, as_of=snapshot.as_of,
        input_hash=input_hash, config_hash=config_hash,
        inventory_item_count=len(positions), purchase_order_line_count=len(line_states),
        summary_counts=counts, inventory_positions=positions,
        purchase_order_line_states=line_states, diagnostics=diagnostics,
        limitations=limitations, run_metadata=run_metadata,
    )
