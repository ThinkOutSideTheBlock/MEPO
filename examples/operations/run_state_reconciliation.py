"""Run MEPO 0.25 operational state reconciliation from a JSON snapshot."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.operations.state_reconciliation import (
    OperationalStateSnapshot,
    reconcile_operational_state,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Operational snapshot JSON")
    parser.add_argument("--output", required=True, type=Path, help="Reconciliation result JSON")
    parser.add_argument(
        "--max-asset-state-age-hours", type=float, default=None,
        help="Optional freshness threshold; stale serviceable assets become unknown",
    )
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    snapshot = OperationalStateSnapshot.model_validate(payload)
    result = reconcile_operational_state(
        snapshot, max_asset_state_age_hours=args.max_asset_state_age_hours
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"status_counts={result.status_counts}")
    print(f"available_asset_count={result.available_asset_count}")
    print(f"diagnostic_count={len(result.diagnostics)}")
    print(f"input_hash={result.input_hash}")
    print(f"result={args.output}")


if __name__ == "__main__":
    main()
