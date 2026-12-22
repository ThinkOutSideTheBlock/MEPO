"""Solve preventive-maintenance task timing under pooled team-hour limits."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.economics.preventive import PreventiveMaintenanceScenario, solve_preventive_maintenance_schedule
from mepo.simulation.preventive import build_scheduled_preventive_maintenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Validated PreventiveMaintenanceScenario JSON")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    scenario = PreventiveMaintenanceScenario.model_validate_json(args.input.read_text(encoding="utf-8"))
    plan = solve_preventive_maintenance_schedule(scenario)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "preventive_maintenance_plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    schedule = build_scheduled_preventive_maintenance(plan) if plan.termination_status == "optimal" else []
    (args.output_dir / "scheduled_preventive_maintenance.json").write_text(
        json.dumps([item.model_dump(mode="json") for item in schedule], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    with (args.output_dir / "scheduled_preventive_maintenance.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = ["task_id", "asset_id", "action_kind", "team_id", "start_time_hours", "end_time_hours",
                  "direct_cost_toman", "post_maintenance_failure_rate_multiplier", "cost_bearer", "source_note"]
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for item in schedule:
            writer.writerow(item.model_dump(mode="json"))
    with (args.output_dir / "candidate_evaluations.csv").open("w", newline="", encoding="utf-8") as stream:
        rows = [item.model_dump(mode="json") for item in plan.candidate_evaluations]
        if rows:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(rows)
        else:
            stream.write("task_id\n")
    print(f"Status={plan.termination_status}; scheduled={plan.planned_task_count}; deferred={plan.deferred_task_count}")
    if plan.objective_total_expected_cost_npv_toman is not None:
        print(f"Expected NPV cost (Toman)={plan.objective_total_expected_cost_npv_toman:,.2f}")
    print(f"Wrote outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
