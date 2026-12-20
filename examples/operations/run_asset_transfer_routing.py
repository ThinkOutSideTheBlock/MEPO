"""Map aggregate geographic moves to physical assets and solve vehicle routes."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from mepo.operations.transfer_routing import AssetTransferRoutingScenario, plan_asset_level_transfers


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in fields})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Validated asset transfer routing scenario JSON")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    scenario = AssetTransferRoutingScenario.model_validate(
        json.loads(args.input.read_text(encoding="utf-8"))
    )
    result = plan_asset_level_transfers(scenario)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "asset_transfer_routing_plan.json").write_text(
        result.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (args.output_dir / "simulation_schedule.json").write_text(
        json.dumps(result.simulation_schedule, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (args.output_dir / "period_routes.json").write_text(
        json.dumps(result.period_routes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    _write_csv(args.output_dir / "asset_assignments.csv", result.asset_assignments, [
        "transfer_id", "lane_id", "asset_id", "origin_zone_id", "destination_zone_id",
        "departure_period", "assignment_status", "channel", "owner_id", "vehicle_id",
        "planned_arrival_time_hours",
    ])
    _write_csv(args.output_dir / "unrouted_decisions.csv", result.unrouted_decisions, [
        "transfer_id", "lane_id", "origin_zone_id", "destination_zone_id", "departure_period",
        "planned_units", "assigned_units", "missing_units", "reason",
    ])
    _write_csv(args.output_dir / "simulation_schedule.csv", result.simulation_schedule, [
        "transfer_id", "asset_id", "lane_id", "departure_time_hours", "planned_arrival_time_hours",
    ])

    lines = [
        "# MEPO 0.13 — Asset-Level Transfer and Vehicle Routing", "",
        f"- Scenario: `{scenario.scenario_id}`",
        f"- Status: `{result.status}`",
        f"- Category: `{result.equipment_category}`",
        f"- Planning date: `{result.planning_start_date.isoformat()}`",
        f"- Aggregate planned moves: {result.planned_asset_moves}",
        f"- Physical assets routed: {result.routed_asset_moves}",
        f"- Unassigned/unrouted assets: {result.unassigned_asset_moves}",
        f"- Aggregate lane transfer cost (Toman): {result.aggregate_lane_transfer_cost_toman:,.0f}",
        f"- Vehicle route cost (Toman): {result.vehicle_route_cost_toman:,.0f}",
        "",
        "## Route batches", "",
        "| Period | Status | Routes | Assets routed | Unassigned decisions |", "|---:|---|---:|---:|---:|",
    ]
    for row in result.period_routes:
        lines.append(
            f"| {row['departure_period']} | {row['status']} | {row.get('route_count', 0)} "
            f"| {row.get('asset_moves_routed', 0)} | {row.get('unassigned_decisions', 0)} |"
        )
    lines += [
        "", "## Simulation hand-off", "",
        "`simulation_schedule.json` contains exactly the `ScheduledAssetTransfer` fields. "
        "Copy its array into `EventSimulationConfig.scheduled_asset_transfers`; the routed service-complete "
        "arrival time is retained and validated against the lane minimum travel time.",
        "", "## Cost interpretation", "",
        "Aggregate lane transfer cost and vehicle route cost are reported separately. They are not summed "
        "because lane cost may already include some contracted transport economics.",
        "", "## Limitations", "",
        *[f"- {value}" for value in result.run_metadata.get("limitations", [])],
    ]
    (args.output_dir / "asset_transfer_routing_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"Scenario={scenario.scenario_id}; status={result.status}; "
        f"routed={result.routed_asset_moves}/{result.planned_asset_moves}; "
        f"unrouted={result.unassigned_asset_moves}"
    )
    print(f"Wrote outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
