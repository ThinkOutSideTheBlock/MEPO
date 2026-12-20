"""Assemble the five MEPO 0.11 analyst-facing CSV/JSON inputs."""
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
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    config = assemble_simulation_config(
        metadata_path=args.metadata,
        segments_path=args.segments,
        choices_path=args.choices,
        listings_path=args.listings,
        suppliers_path=args.suppliers,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(config.model_dump_json(indent=2), encoding="utf-8")
    print(f"Validated scenario {config.scenario_id!r} / policy {config.policy_id!r}")
    print(f"Segments={len(config.segments)}; listings={len(config.listings)}; suppliers={len(config.supplier_policies)}")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
