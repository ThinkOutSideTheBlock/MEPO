"""Run MEPO 0.25.1 inventory and procurement state reconciliation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.operations.inventory_reconciliation import (
    InventoryProcurementSnapshot,
    InventoryReconciliationConfig,
    reconcile_inventory_procurement,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Inventory/procurement snapshot JSON")
    parser.add_argument("--output", required=True, type=Path, help="Reconciliation result JSON")
    parser.add_argument("--config", type=Path, default=None, help="Optional reconciliation config JSON")
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    snapshot = InventoryProcurementSnapshot.model_validate(payload)
    config = None
    if args.config is not None:
        config = InventoryReconciliationConfig.model_validate(
            json.loads(args.config.read_text(encoding="utf-8"))
        )
    result = reconcile_inventory_procurement(snapshot, config=config)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"inventory_item_count={result.inventory_item_count}")
    print(f"purchase_order_line_count={result.purchase_order_line_count}")
    print(f"summary_counts={result.summary_counts}")
    print(f"diagnostic_count={len(result.diagnostics)}")
    print(f"input_hash={result.input_hash}")
    print(f"config_hash={result.config_hash}")
    print(f"result={args.output}")


if __name__ == "__main__":
    main()
