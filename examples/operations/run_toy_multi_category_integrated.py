"""Run the synthetic MEPO 0.16 multi-category shared-fleet demonstration."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from examples.operations.build_toy_multi_category_integrated import build_scenario
from mepo.operations.integrated import solve_integrated_operations


def main() -> None:
    scenario = build_scenario()
    plan = solve_integrated_operations(scenario)
    root = Path("outputs/0.16/multi_category_shared_fleet")
    root.mkdir(parents=True, exist_ok=True)
    synthetic_input = Path("data/synthetic/integrated/integrated_operations_scenario_0_16.json")
    synthetic_input.parent.mkdir(parents=True, exist_ok=True)
    synthetic_input.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")

    plan_path = root / "multi_category_shared_fleet_plan.json"
    plan_path.write_text(plan.model_dump_json(indent=2) + "\n", encoding="utf-8")

    assets = {asset.asset_id: asset for asset in scenario.assets}
    route_rows = []
    for route in plan.route_selections:
        vehicle = next(v for v in scenario.vehicles if v.vehicle_id == route.vehicle_id)
        for stop in route.stops:
            asset_id = stop.get("asset_id")
            asset = assets.get(asset_id)
            route_rows.append({
                "period": route.period,
                "vehicle_id": route.vehicle_id,
                "equipment_category": asset.equipment_category if asset else "",
                "asset_id": asset_id or "",
                "task_id": stop["task_id"],
                "task_type": stop["task_type"],
                "service_start_min": stop["service_start_min"],
                "load_after_units": stop["load_after_units"],
                "load_after_kg": stop["load_after_kg"],
                "load_after_m3": stop["load_after_m3"],
                "vehicle_capacity_units": vehicle.capacity_units,
                "vehicle_max_payload_weight_kg": vehicle.max_payload_weight_kg,
                "vehicle_max_payload_volume_m3": vehicle.max_payload_volume_m3,
            })
    csv_path = root / "multi_category_route_load.csv"
    if route_rows:
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(route_rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(route_rows)
    else:
        csv_path.write_text("period,vehicle_id,equipment_category,asset_id,task_id,task_type,service_start_min,load_after_units,load_after_kg,load_after_m3,vehicle_capacity_units,vehicle_max_payload_weight_kg,vehicle_max_payload_volume_m3\n", encoding="utf-8")

    outcome_rows = [row.model_dump(mode="json") for row in plan.demand_outcomes if row.demand_units]
    route_summary = []
    for route in plan.route_selections:
        vehicle = next(v for v in scenario.vehicles if v.vehicle_id == route.vehicle_id)
        route_summary.append({
            "period": route.period,
            "vehicle_id": route.vehicle_id,
            "assets": route.moved_asset_ids,
            "categories": route.equipment_categories,
            "max_load_units": max(float(stop["load_after_units"]) for stop in route.stops),
            "max_load_weight_kg": max(float(stop["load_after_kg"]) for stop in route.stops),
            "max_load_volume_m3": max(float(stop["load_after_m3"]) for stop in route.stops),
            "capacity_units": vehicle.capacity_units,
            "max_payload_weight_kg": vehicle.max_payload_weight_kg,
            "max_payload_volume_m3": vehicle.max_payload_volume_m3,
        })
    report = {
        "scenario_id": scenario.scenario_id,
        "data_provenance": "synthetic",
        "status": plan.status,
        "objective_cost_toman": plan.objective_cost_toman,
        "equipment_categories": scenario.equipment_categories,
        "physical_asset_count": len(scenario.assets),
        "vehicle_count": len(scenario.vehicles),
        "moved_asset_count": plan.moved_asset_count,
        "total_served_units": plan.total_served_units,
        "total_unmet_units": plan.total_unmet_units,
        "route_selections": route_summary,
        "demand_outcomes": outcome_rows,
        "limitations": plan.run_metadata["limitations"],
        "run_metadata": plan.run_metadata,
    }
    report_json_path = root / "multi_category_shared_fleet_report.json"
    report_json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# MEPO 0.16 — Synthetic Multi-Category Shared-Fleet Demonstration",
        "",
        "> All inputs and results in this report are synthetic software fixtures, not observed marketplace evidence or operating recommendations.",
        "",
        f"- Scenario: `{scenario.scenario_id}`",
        f"- Solver status: **{plan.status}**",
        f"- Categories in one solve: {', '.join(scenario.equipment_categories)}",
        f"- Unique physical assets: {len(scenario.assets)}",
        f"- Fleet vehicles: {len(scenario.vehicles)}",
        f"- Selected physical transfers: {plan.moved_asset_count}",
        f"- Demand served: {plan.total_served_units}",
        f"- Demand unmet: {plan.total_unmet_units}",
        f"- Objective cost: {plan.objective_cost_toman:,.2f} Toman" if plan.objective_cost_toman is not None else "- Objective cost: unavailable",
        "",
        "## Shared vehicle route columns",
        "",
    ]
    for route in route_summary:
        lines += [
            f"### Period {route['period']} — `{route['vehicle_id']}`",
            f"- Assets: {', '.join(route['assets'])}",
            f"- Categories: {', '.join(route['categories'])}",
            f"- Maximum load: {route['max_load_units']:.2f} units; {route['max_load_weight_kg']:.2f} kg; {route['max_load_volume_m3']:.3f} m³",
            f"- Declared capacity: {route['capacity_units']:.2f} units; {route['max_payload_weight_kg']:.2f} kg; {route['max_payload_volume_m3']:.3f} m³",
            "",
        ]
    lines += ["## Positive-demand outcomes", "", "| Category | Zone | Period | Demand | Served | Unmet |", "|---|---|---:|---:|---:|---:|"]
    for row in outcome_rows:
        lines.append(
            f"| {row['equipment_category']} | {row['zone_id']} | {row['period']} | {row['demand_units']} | {row['served_units']} | {row['unmet_units']} |"
        )
    lines += ["", "## Interpretation boundary", "", "The objective is a model cost under synthetic assumptions. It is not accounting profit, project NPV, or a purchase recommendation. Optimality is scoped to the fully generated, bounded route-column universe and the deterministic assumptions recorded in the plan metadata.", ""]
    report_md_path = root / "multi_category_shared_fleet_report.md"
    report_md_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"status={plan.status}; categories={len(scenario.equipment_categories)}; moved={plan.moved_asset_count}; served={plan.total_served_units}; unmet={plan.total_unmet_units}")
    print(f"wrote {plan_path}")
    print(f"wrote {report_md_path}")
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
