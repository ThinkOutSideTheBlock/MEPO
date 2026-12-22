"""Run the two-stage stochastic spare-parts planner from a JSON scenario."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.economics.stochastic_spares import (
    StochasticSparePlanningScenario,
    solve_stochastic_spare_planning,
)


def _write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True, type=Path, help="JSON StochasticSparePlanningScenario")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    payload = json.loads(args.scenario.read_text(encoding="utf-8"))
    scenario = StochasticSparePlanningScenario.model_validate(payload)
    result = solve_stochastic_spare_planning(scenario)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "stochastic_spare_planning_result.json").write_text(
        result.model_dump_json(indent=2), encoding="utf-8",
    )
    _write_csv(
        args.output_dir / "first_stage_regular_orders.csv",
        [row.model_dump(mode="json") for row in result.first_stage_regular_orders],
        ["supplier_id", "part_id", "location_id", "order_day_index", "nominal_arrival_day_index",
         "quantity_units", "unit_cost_toman", "fixed_order_cost_toman", "total_cost_npv_toman", "source_note"],
    )
    summary_rows = []
    inventory_rows = []
    unmet_rows = []
    emergency_rows = []
    for item in result.scenario_results:
        summary_rows.append({
            "scenario_id": item.scenario_id, "probability": item.probability,
            "recourse_cost_npv_toman": item.recourse_cost_npv_toman,
            "emergency_procurement_cost_npv_toman": item.emergency_procurement_cost_npv_toman,
            "inventory_holding_cost_npv_toman": item.inventory_holding_cost_npv_toman,
            "planned_shortage_cost_npv_toman": item.planned_shortage_cost_npv_toman,
            "corrective_shortage_cost_npv_toman": item.corrective_shortage_cost_npv_toman,
            "safety_stock_shortfall_cost_npv_toman": item.safety_stock_shortfall_cost_npv_toman,
        })
        inventory_rows.extend(row.model_dump(mode="json") for row in item.inventory_projection)
        unmet_rows.extend(row.model_dump(mode="json") for row in item.unmet_spare_demands)
        emergency_rows.extend(row.model_dump(mode="json") for row in item.emergency_orders)
    _write_csv(
        args.output_dir / "scenario_recourse_summary.csv", summary_rows,
        ["scenario_id", "probability", "recourse_cost_npv_toman", "emergency_procurement_cost_npv_toman",
         "inventory_holding_cost_npv_toman", "planned_shortage_cost_npv_toman",
         "corrective_shortage_cost_npv_toman", "safety_stock_shortfall_cost_npv_toman"],
    )
    _write_csv(
        args.output_dir / "scenario_inventory_projection.csv", inventory_rows,
        ["scenario_id", "part_id", "location_id", "day_index", "opening_units", "regular_receipts_units",
         "emergency_receipts_units", "planned_demand_units", "planned_unmet_units", "corrective_demand_units",
         "corrective_unmet_units", "closing_units", "safety_stock_units", "safety_stock_shortfall_units"],
    )
    _write_csv(
        args.output_dir / "scenario_unmet_spares.csv", unmet_rows,
        ["scenario_id", "part_id", "location_id", "day_index", "demand_type", "demand_units", "unmet_units",
         "shortage_cost_npv_toman"],
    )
    _write_csv(
        args.output_dir / "scenario_emergency_orders.csv", emergency_rows,
        ["scenario_id", "supplier_id", "part_id", "location_id", "order_day_index", "arrival_day_index",
         "quantity_units", "unit_cost_toman", "fixed_order_cost_toman", "total_cost_npv_toman", "source_note"],
    )
    print(f"MEPO {result.model_version}: {result.termination_status}; objective={result.objective_total_system_cost_npv_toman}")
    print(f"Wrote stochastic spare planning outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
