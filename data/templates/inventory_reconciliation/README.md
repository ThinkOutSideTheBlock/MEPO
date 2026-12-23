# Inventory and Procurement Reconciliation Data Templates

These templates describe a single as-of snapshot for inventory and procurement under platform responsibility. Use the JSON snapshot contract as the canonical input. CSV files are source-data collection aids and must be assembled into the corresponding arrays before validation.

## Files

- `inventory_balances_template.csv`: one row per item type, item ID, and warehouse location. The four physical condition quantities partition the physical count. `book_on_hand_units` is the recorded book balance.
- `reservations_template.csv`: one row per reservation. Only `active` reservations reduce available-to-allocate stock. Released, fulfilled, and cancelled rows are retained as source evidence but do not reduce it.
- `purchase_order_lines_template.csv`: one row per purchase-order line. `cancelled_units` and `failed_units` apply only to quantities not dispatched. The nominal and revised expected delivery timestamps apply to the unshipped balance.
- `shipments_template.csv`: one row per actual dispatch. A purchase-order line may have multiple shipments. `lost_units` and `returned_units` are dispositions of dispatched quantity.
- `goods_receipts_template.csv`: one row per receipt event. `received_units` must equal accepted, rejected, and inspection-hold units. `posted_to_inventory_units` cannot exceed accepted units.

## Scope and safeguards

- Include only stock and procurement for which the platform is responsible. Independent-owner inventory is outside this snapshot.
- `equipment_stock` means procured equipment not yet registered as an operational asset. Do not duplicate an asset already present in the 0.25.0 asset registry.
- All timestamps must include a timezone and may not be later than the snapshot `as_of` except expected-delivery/arrival timestamps.
- Do not convert an open purchase order into physical inventory. Dispatched quantity is pipeline; goods receipt is a separate event; current inventory remains sourced from the inventory-balance snapshot.
- The reconciler does not post receipts, adjust balances, or execute procurement actions.
