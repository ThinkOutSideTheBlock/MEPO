"""Solve MEPO's multistage scenario-tree spare-parts planning model."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.economics.multistage_spares import MultistageSparePlanningScenario, solve_multistage_spare_planning


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in columns})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True, type=Path, help="JSON MultistageSparePlanningScenario")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    payload = json.loads(args.scenario.read_text(encoding="utf-8"))
    scenario = MultistageSparePlanningScenario.model_validate(payload)
    result = solve_multistage_spare_planning(scenario)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "multistage_spare_planning_result.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    write_csv(args.output_dir / "node_orders.csv", [x.model_dump(mode="json") for x in result.orders], [
        "decision_type", "information_node_id", "order_day_index", "supplier_id", "part_id", "location_id",
        "nominal_arrival_day_index", "quantity_units", "unit_cost_toman", "fixed_order_cost_toman",
        "order_cost_npv_toman", "source_note",
    ])
    write_csv(args.output_dir / "open_orders_carried_forward.csv", [x.model_dump(mode="json") for x in result.open_orders_carried_forward], [
        "order_id", "order_type", "supplier_id", "part_id", "location_id", "quantity_units",
        "nominal_arrival_day_index", "status", "expected_arrival_day_index", "source_note",
    ])
    write_csv(args.output_dir / "node_inventory_projection.csv", [x.model_dump(mode="json") for x in result.inventory_projection], [
        "node_id", "parent_node_id", "day_index", "node_probability", "part_id", "location_id", "opening_units",
        "regular_receipts_units", "emergency_receipts_units", "regular_in_transit_units", "emergency_in_transit_units",
        "planned_demand_units", "planned_unmet_units",
        "corrective_demand_units", "corrective_unmet_units", "closing_units", "safety_stock_units",
        "safety_stock_shortfall_units",
    ])
    write_csv(args.output_dir / "leaf_path_costs.csv", [x.model_dump(mode="json") for x in result.leaf_costs], [
        "leaf_node_id", "probability", "total_path_cost_npv_toman",
    ])
    print(f"MEPO {result.model_version}: {result.termination_status}; objective={result.objective_total_system_cost_npv_toman}")
    print(f"Information nodes: {len(result.node_probabilities)}; orders: {len(result.orders)}")
    print(f"Wrote multistage spare outputs to {args.output_dir}")
    if result.termination_status not in {"optimal", "time_limit"}:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
