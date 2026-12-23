# MEPO 0.25.1 — Inventory and Procurement State Reconciliation

## Purpose

Version 0.25.1 reconciles platform-controlled warehouse stock and the purchase-order-to-receipt pipeline. It provides a deterministic, auditable view of current stock, reservations, open purchase-order quantities, dispatched shipments, and goods receipts. It does not replace the deterministic, stochastic, or multistage spare-parts planners already present in MEPO.

## Data domains

The input snapshot contains five independent collections:

1. Inventory balances, keyed by `(item_type, item_id, location_id)`.
2. Reservations, keyed by reservation ID.
3. Purchase-order lines, keyed by PO-line ID.
4. Shipments, keyed by shipment ID and linked to a PO line.
5. Goods receipts, keyed by receipt ID and linked to a shipment.

`item_type` is either `spare_part` or `equipment_stock`. Equipment stock is limited to equipment procured by the platform but not yet registered as an operational physical asset. A registered asset belongs to the asset-state domain and must not also be counted as equipment stock.

Only stock and procurement under platform responsibility belong in the snapshot. Independent-owner stock and supplier-owned marketplace listings are out of scope.

## Inventory reconciliation

The physical count is the sum of the four physical condition classes:

\[
PhysicalCount = Serviceable + Quarantined + Damaged + InspectionHold
\]

`book_on_hand_units` is the warehouse book quantity physically on hand at the snapshot cutoff; open POs and goods in transit must not be included in this number.

The reported book/physical variance is:

\[
StockVariance = PhysicalCount - BookOnHand
\]

An active reservation is a commitment over serviceable stock, not a physical stock condition. Therefore:

\[
AvailableToAllocate = \max(0, Serviceable - ActiveReservations)
\]

Reservations exceeding serviceable stock are reported as an error. Book/physical variances are reported; no balance is automatically adjusted.

## Procurement pipeline

For each PO line, dispatched quantity is the sum of its shipment rows. Cumulative cancelled and supplier-failed quantities apply only to quantities not dispatched.

\[
OpenToShip = \max(0, Ordered - Cancelled - Failed - Shipped)
\]

For each shipment:

\[
InTransit = \max(0, Shipped - Received - Lost - Returned)
\]

Goods receipt quantities are partitioned:

\[
Received = Accepted + Rejected + InspectionHold
\]

Accepted goods marked as posted to inventory are reported separately. The reconciler never adds receipts to book or physical stock: the inventory-balance snapshot remains the sole current-stock source. This avoids double-counting receipts already reflected in the warehouse balance. Accepted-but-not-posted quantities are reported as a diagnostic, not silently treated as stock.

Over-shipped PO lines and receipts exceeding the quantity available on their shipment remain visible as data conflicts. The reconciler does not silently clip or repair source quantities.

## Reproducibility

The result includes a deterministic input hash and configuration hash using MEPO's shared `stable_payload_hash` helper. `run_metadata` is generated with the shared `build_run_metadata` helper and records model version, input-contract version, assumptions, and limitations.

Configuration currently contains:

- `count_variance_tolerance_units`: absolute stock-count variance at or below this threshold is retained in the result but does not emit a variance warning.
- `overdue_grace_hours`: grace applied when reporting open PO balances or in-transit shipments past their expected date.

## CLI

```bash
python -m examples.operations.run_inventory_reconciliation \
  --input data/synthetic/inventory_reconciliation/snapshot_0_25_1.json \
  --output outputs/0.25.1/inventory_procurement_reconciliation/result.json
```

An optional JSON configuration may be supplied with `--config`.

## Scope boundaries

- No WMS/ERP/supplier-portal integration is provided.
- No PO issue, cancellation, amendment, approval, payment, stock adjustment, or receipt posting is executed.
- Historical purchase costs are sunk source facts; no historical cost is recalculated, paid, reversed, or charged again.
- Independent-owner stock is excluded.
- Registered physical assets must not be duplicated as warehouse equipment stock.
- This result is not automatically converted to `MultistageSparePlanningScenario`. A separate rolling-horizon adapter and snapshot-diff process belong to 0.25.2.
- Synthetic examples validate software mechanics, not actual supplier performance or market economics.
