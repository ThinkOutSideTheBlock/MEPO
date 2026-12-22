"""Assemble a preventive-maintenance planning scenario from strict CSV/JSON files."""
from __future__ import annotations

import argparse
from pathlib import Path

from mepo.economics.preventive_ingestion import assemble_preventive_maintenance_scenario


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--tasks", required=True, type=Path)
    parser.add_argument("--teams", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    scenario = assemble_preventive_maintenance_scenario(
        metadata_path=args.metadata, tasks_path=args.tasks, teams_path=args.teams,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
    print(f"Validated {len(scenario.tasks)} maintenance tasks and {len(scenario.teams)} teams")
    print(f"Scenario={scenario.scenario_id}; horizon={scenario.horizon_days} days; provenance={scenario.data_provenance}")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
