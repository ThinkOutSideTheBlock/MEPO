"""Assemble MEPO 0.21 simulation inputs from strict analyst-facing CSV/JSON files."""
from __future__ import annotations

import argparse
from pathlib import Path

from mepo.simulation.ingestion import assemble_simulation_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--segments", required=True, type=Path)
    parser.add_argument("--choices", required=True, type=Path)
    parser.add_argument("--listings", required=True, type=Path)
    parser.add_argument("--suppliers", required=True, type=Path)
    parser.add_argument("--transfer-lanes", type=Path)
    parser.add_argument("--asset-initial-locations", type=Path)
    parser.add_argument("--scheduled-transfers", type=Path)
    parser.add_argument("--asset-reliability-policies", type=Path)
    parser.add_argument("--scheduled-preventive-maintenance", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    config = assemble_simulation_config(
        metadata_path=args.metadata,
        segments_path=args.segments,
        choices_path=args.choices,
        listings_path=args.listings,
        suppliers_path=args.suppliers,
        transfer_lanes_path=args.transfer_lanes,
        asset_initial_locations_path=args.asset_initial_locations,
        scheduled_transfers_path=args.scheduled_transfers,
        asset_reliability_policies_path=args.asset_reliability_policies,
        scheduled_preventive_maintenance_path=args.scheduled_preventive_maintenance,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(config.model_dump_json(indent=2), encoding="utf-8")
    print(f"Validated scenario {config.scenario_id!r} / policy {config.policy_id!r}")
    print(
        f"Segments={len(config.segments)}; listings={len(config.listings)}; "
        f"suppliers={len(config.supplier_policies)}; transfer_lanes={len(config.transfer_lanes)}; "
        f"scheduled_transfers={len(config.scheduled_asset_transfers)}; "
        f"reliability_policies={len(config.asset_reliability_policies)}; "
        f"scheduled_preventive_maintenance={len(config.scheduled_preventive_maintenance)}"
    )
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
