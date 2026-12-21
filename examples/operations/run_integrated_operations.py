"""Solve MEPO 0.17 multi-category, multi-trip integrated fleet operations."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from mepo.economics.lifecycle import build_lifecycle_valuation_report
from mepo.operations.integrated import IntegratedOperationsScenario, solve_integrated_operations


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fields})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    scenario = IntegratedOperationsScenario.model_validate(json.loads(args.input.read_text(encoding="utf-8")))
    result = solve_integrated_operations(scenario)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "integrated_operations_plan.json").write_text(
        result.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (args.output_dir / "simulation_schedule.json").write_text(
        json.dumps(result.simulation_schedule, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    write_csv(args.output_dir / "purchase_decisions.csv",
              [row.model_dump(mode="json") for row in result.purchase_decisions],
              ["asset_id", "home_zone_id", "available_from_period", "purchase_cost_toman",
               "installation_commissioning_cost_toman", "total_capex_toman",
               "lifecycle_npv_cost_toman", "equivalent_daily_ownership_cost_toman"])
    (args.output_dir / "lifecycle_valuation_report.json").write_text(
        build_lifecycle_valuation_report(scenario.lifecycle_profiles).model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    ) if scenario.lifecycle_profiles else None
    write_csv(args.output_dir / "lifecycle_valuations.csv",
              [row.model_dump(mode="json") for row in result.lifecycle_valuations],
              ["asset_id", "useful_life_months", "acquisition_cost_toman", "installation_commissioning_cost_toman",
               "initial_capex_toman", "planned_maintenance_pv_toman", "expected_repair_pv_toman",
               "insurance_pv_toman", "downtime_pv_toman", "disposal_cost_pv_toman",
               "residual_value_pv_toman", "net_terminal_cost_pv_toman", "lifecycle_npv_cost_toman",
               "equivalent_monthly_ownership_cost_toman", "equivalent_daily_ownership_cost_toman",
               "straight_line_economic_depreciation_per_month_toman", "annual_discount_rate",
               "monthly_discount_rate", "calculation_hash"])
    write_csv(args.output_dir / "asset_moves.csv",
              [row.model_dump(mode="json") for row in result.asset_moves],
              ["transfer_id", "asset_id", "equipment_category", "lane_id", "origin_zone_id", "destination_zone_id",
               "period", "vehicle_id", "trip_number", "asset_lock_time_hours", "departure_time_hours",
               "planned_arrival_time_hours", "non_vehicle_transfer_cost_toman"])
    write_csv(args.output_dir / "demand_outcomes.csv",
              [row.model_dump(mode="json") for row in result.demand_outcomes],
              ["equipment_category", "zone_id", "period", "demand_units", "served_units", "unmet_units", "unmet_penalty_toman"])
    write_csv(args.output_dir / "asset_balances.csv",
              [row.model_dump(mode="json") for row in result.asset_balances],
              ["asset_id", "period", "zone_id", "present_in_zone", "available_for_new_rental", "occupied_by_rental"])
    route_load_rows = []
    for route in result.route_selections:
        for stop in route.stops:
            route_load_rows.append({
                "period": route.period,
                "vehicle_id": route.vehicle_id,
                "route_column_id": route.route_column_id,
                **stop,
            })
    write_csv(args.output_dir / "route_loads.csv", route_load_rows,
              ["period", "vehicle_id", "route_column_id", "trip_number", "task_id", "task_type",
               "equipment_category", "asset_id", "location_id", "pair_id", "pair_role",
               "service_start_min", "service_min", "load_delta", "load_after_units",
               "load_delta_kg", "load_after_kg", "load_delta_m3", "load_after_m3"])

    trip_rows = []
    for route in result.route_selections:
        for trip in route.trips:
            trip_rows.append({
                "period": route.period, "vehicle_id": route.vehicle_id,
                "trip_number": trip.trip_number,
                "departure_min": trip.departure_min, "return_min": trip.return_min,
                "elapsed_min": trip.elapsed_min, "total_distance_km": trip.total_distance_km,
                "route_column_id": route.route_column_id,
            })
    write_csv(args.output_dir / "vehicle_trip_schedules.csv", trip_rows,
              ["period", "vehicle_id", "trip_number", "departure_min", "return_min",
               "elapsed_min", "total_distance_km", "route_column_id"])

    lines = [
        "# MEPO 0.18 — Integrated Multi-Category Multi-Trip Asset Lifecycle Plan", "",
        f"- Scenario: `{scenario.scenario_id}`", f"- Status: `{result.status}`",
        f"- Categories: `{', '.join(scenario.equipment_categories)}`",
        f"- Planning periods: {scenario.horizon_periods}",
        f"- Objective net cost (Toman): {result.objective_cost_toman:,.0f}" if result.objective_cost_toman is not None else "- Objective cost: unavailable",
        f"- Platform service net contribution (Toman): {result.platform_service_contribution_toman:,.0f}",
        f"- Purchase objective charge (Toman): {result.purchase_cost_toman:,.0f}",
        f"- Purchase capex cash outflow (Toman): {result.purchase_capex_toman:,.0f}",
        f"- Lifecycle ownership cost allocated to horizon (Toman): {result.lifecycle_ownership_cost_toman:,.0f}",
        f"- Economic depreciation reported, not added to objective (Toman): {result.economic_depreciation_toman:,.0f}",
        f"- Lifecycle mode: `{result.lifecycle_mode}`",
        f"- Vehicle route cost (Toman): {result.vehicle_route_cost_toman:,.0f}",
        f"- Non-vehicle transfer cost (Toman): {result.non_vehicle_transfer_cost_toman:,.0f}",
        f"- Unmet demand penalty (Toman): {result.unmet_penalty_toman:,.0f}",
        f"- Purchased assets: {result.purchased_asset_count}",
        f"- Moved assets: {result.moved_asset_count}",
        f"- Served units: {result.total_served_units}",
        f"- Unmet units: {result.total_unmet_units}",
        f"- Route columns generated: {result.route_columns_generated}",
        "", "## Selected vehicle routes", "",
        "| Period | Vehicle | Trips | Categories | Assets moved | Schedule cost (Toman) |", "|---:|---|---:|---|---:|---:|",
    ]
    for route in result.route_selections:
        route_categories = ", ".join(route.equipment_categories)
        lines.append(f"| {route.period} | {route.vehicle_id} | {route.trip_count} | {route_categories} | {len(route.moved_asset_ids)} | {route.route_cost_toman:,.0f} |")
    lines += [
        "", "## Selected purchases", "", "| Asset | Home zone | Available period | Cost (Toman) |", "|---|---|---:|---:|",
    ]
    for purchase in result.purchase_decisions:
        lines.append(
            f"| {purchase.asset_id} | {purchase.home_zone_id} | {purchase.available_from_period} "
            f"| {purchase.purchase_cost_toman:,.0f} | {purchase.total_capex_toman or purchase.purchase_cost_toman:,.0f} "
            f"| {purchase.equivalent_daily_ownership_cost_toman or 0:,.0f} |"
        )
    lines += [
        "", "## Optimality and interpretation boundary", "",
        *[f"- {value}" for value in result.run_metadata.get("limitations", [])],
        "", "## Run metadata", "", "```json",
        json.dumps(result.run_metadata, indent=2, ensure_ascii=False), "```",
    ]
    (args.output_dir / "integrated_operations_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Scenario={scenario.scenario_id}; status={result.status}; categories={len(scenario.equipment_categories)}")
    print(f"Objective={result.objective_cost_toman}; served={result.total_served_units}; unmet={result.total_unmet_units}")
    print(f"Purchased={result.purchased_asset_count}; moved={result.moved_asset_count}; route_columns={result.route_columns_generated}")
    print(f"Selected vehicle-day schedules={len(result.route_selections)}; trips={sum(route.trip_count for route in result.route_selections)}")
    print(f"Wrote outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
