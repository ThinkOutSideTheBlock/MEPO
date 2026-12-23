"""Build a paired synthetic input for the MEPO 0.25.2 rolling-horizon demo.

The previous inventory snapshot is deliberately set before the partial goods
receipt. The current snapshot uses the existing 0.25.1 fixture, where the
accepted receipt quantity is already reflected in the warehouse balance.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSET_FIXTURE = ROOT / "data/synthetic/operational_state/snapshot_0_25.json"
INVENTORY_FIXTURE = ROOT / "data/synthetic/inventory_reconciliation/snapshot_0_25_1.json"
OUTPUT = ROOT / "data/synthetic/rolling_horizon/rolling_horizon_input_0_25_2.json"


def main() -> None:
    asset_base = json.loads(ASSET_FIXTURE.read_text(encoding="utf-8"))
    inventory_current = json.loads(INVENTORY_FIXTURE.read_text(encoding="utf-8"))

    previous_asset = copy.deepcopy(asset_base)
    previous_asset["snapshot_id"] = "SYNTHETIC-OPS-2026-12-22T09:00:00Z"
    previous_asset["as_of"] = "2026-12-22T09:00:00Z"

    current_asset = copy.deepcopy(asset_base)
    current_asset["snapshot_id"] = "SYNTHETIC-OPS-2026-12-23T09:00:00Z"
    current_asset["as_of"] = "2026-12-23T09:00:00Z"

    previous_inventory = copy.deepcopy(inventory_current)
    previous_inventory["snapshot_id"] = "SYNTHETIC-INVENTORY-2026-12-22T09:00:00Z"
    previous_inventory["as_of"] = "2026-12-22T09:00:00Z"
    previous_inventory["inventory_balances"] = [
        {
            "item_id": "OXY-FILTER",
            "item_type": "spare_part",
            "location_id": "DEPOT-A",
            "book_on_hand_units": 7,
            "serviceable_units": 5,
            "quarantined_units": 1,
            "damaged_units": 1,
            "inspection_hold_units": 0,
            "counted_at": "2026-12-22T08:30:00Z",
            "source_note": "Synthetic pre-receipt warehouse balance; not observed inventory.",
        },
        {
            "item_id": "OXY-CONCENTRATOR-MODEL-A",
            "item_type": "equipment_stock",
            "location_id": "DEPOT-A",
            "book_on_hand_units": 2,
            "serviceable_units": 2,
            "quarantined_units": 0,
            "damaged_units": 0,
            "inspection_hold_units": 0,
            "counted_at": "2026-12-22T08:30:00Z",
            "source_note": "Synthetic unregistered equipment stock; not an operational asset.",
        },
    ]
    previous_inventory["purchase_order_lines"] = copy.deepcopy(
        previous_inventory["purchase_order_lines"]
    )
    for row in previous_inventory["purchase_order_lines"]:
        row["expected_delivery_at"] = "2026-12-22T10:00:00Z"
    previous_inventory["shipments"] = copy.deepcopy(previous_inventory["shipments"])
    for row in previous_inventory["shipments"]:
        row["expected_arrival_at"] = "2026-12-22T10:00:00Z"
    previous_inventory["goods_receipts"] = []
    for row in previous_inventory["inventory_balances"]:
        row["counted_at"] = "2026-12-22T08:30:00Z"

    current_inventory = copy.deepcopy(inventory_current)
    current_inventory["snapshot_id"] = "SYNTHETIC-INVENTORY-2026-12-23T09:00:00Z"
    current_inventory["as_of"] = "2026-12-23T09:00:00Z"

    comparison = {
        "comparison_id": "SYNTHETIC-ROLLING-HORIZON-0.25.2-001",
        "previous": {
            "snapshot_id": "SYNTHETIC-PAIR-2026-12-22-001",
            "cutoff_at": "2026-12-22T09:00:00Z",
            "operational_state_snapshot": previous_asset,
            "inventory_procurement_snapshot": previous_inventory,
            "max_component_age_hours": 24.0,
        },
        "current": {
            "snapshot_id": "SYNTHETIC-PAIR-2026-12-23-001",
            "cutoff_at": "2026-12-23T09:00:00Z",
            "operational_state_snapshot": current_asset,
            "inventory_procurement_snapshot": current_inventory,
            "max_component_age_hours": 24.0,
        },
        "previous_recommendations": [
            {
                "recommendation_id": "REC-FILTER-OLD",
                "originating_run_id": "RUN-0.25.1-OLD",
                "action_type": "purchase_spare_part",
                "target_entity_type": "inventory_item",
                "target_entity_id": "OXY-FILTER",
                "item_type": "spare_part",
                "item_id": "OXY-FILTER",
                "location_id": "DEPOT-A",
                "supplier_id": "SUPPLIER-A",
                "quantity_units": 10,
                "planning_window_start_at": "2026-12-24T00:00:00Z",
                "planning_window_end_at": "2026-12-28T00:00:00Z",
                "policy_context_hash": "synthetic-policy-context-v1",
                "status": "proposed",
                "source_note": "Synthetic previous-run proposal.",
            }
        ],
        "current_recommendations": [
            {
                "recommendation_id": "REC-FILTER-NEW",
                "originating_run_id": "RUN-0.25.2-NEW",
                "action_type": "purchase_spare_part",
                "target_entity_type": "inventory_item",
                "target_entity_id": "OXY-FILTER",
                "item_type": "spare_part",
                "item_id": "OXY-FILTER",
                "location_id": "DEPOT-A",
                "supplier_id": "SUPPLIER-A",
                "quantity_units": 10,
                "planning_window_start_at": "2026-12-24T00:00:00Z",
                "planning_window_end_at": "2026-12-28T00:00:00Z",
                "policy_context_hash": "synthetic-policy-context-v1",
                "status": "proposed",
                "source_note": "Synthetic current-run proposal used to demonstrate duplicate detection.",
            }
        ],
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(comparison, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"input={OUTPUT}")
    print(f"bytes={OUTPUT.stat().st_size}")


if __name__ == "__main__":
    main()
