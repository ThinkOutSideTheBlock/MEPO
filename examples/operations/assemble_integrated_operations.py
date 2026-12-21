"""Assemble strict analyst CSVs into a validated MEPO 0.14 JSON scenario."""
from __future__ import annotations

import argparse
from pathlib import Path

from mepo.operations.integrated_ingestion import assemble_integrated_scenario


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    args = parser.parse_args()
    scenario = assemble_integrated_scenario(args.input_dir, args.metadata)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Assembled {scenario.scenario_id}; assets={len(scenario.assets)}; zones={len(scenario.zones)}; periods={scenario.horizon_periods}")
    print(f"Wrote {args.output_json}")


if __name__ == "__main__":
    main()
