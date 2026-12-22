"""Jointly schedule preventive maintenance and procure required spare parts."""
from __future__ import annotations

import argparse
import json
import csv
from pathlib import Path

from mepo.economics.preventive import PreventiveMaintenanceScenario
from mepo.economics.spares import (
    MaintenancePartRequirement, SpareAwareMaintenanceScenario, SparePartInventory,
    SparePartSupplierOption, solve_spare_aware_maintenance,
)
from mepo.estimation.ingestion import read_validated_csv, write_records_csv
from mepo.simulation.preventive import build_scheduled_preventive_maintenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maintenance-scenario", required=True, type=Path)
    parser.add_argument("--part-requirements", required=True, type=Path)
    parser.add_argument("--inventory", required=True, type=Path)
    parser.add_argument("--suppliers", required=True, type=Path)
    parser.add_argument("--provenance", required=True, choices=["observed", "synthetic", "mixed"])
    parser.add_argument("--provenance-note", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    maintenance = PreventiveMaintenanceScenario.model_validate_json(
        args.maintenance_scenario.read_text(encoding="utf-8")
    )
    scenario = SpareAwareMaintenanceScenario(
        maintenance_scenario=maintenance,
        part_requirements=read_validated_csv(args.part_requirements, MaintenancePartRequirement),
        inventories=read_validated_csv(args.inventory, SparePartInventory),
        supplier_options=read_validated_csv(args.suppliers, SparePartSupplierOption),
        data_provenance=args.provenance, data_provenance_note=args.provenance_note,
    )
    plan = solve_spare_aware_maintenance(scenario)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "spare_aware_maintenance_plan.json").write_text(
        plan.model_dump_json(indent=2), encoding="utf-8",
    )
    write_records_csv(args.output_dir / "spare_purchase_orders.csv", plan.purchase_orders, columns=[
        "supplier_id", "part_id", "location_id", "order_day_index", "arrival_day_index",
        "quantity_units", "unit_cost_toman", "fixed_order_cost_toman", "total_order_cost_toman", "source_note",
    ])
    write_records_csv(args.output_dir / "spare_inventory_projection.csv", plan.inventory_projection, columns=[
        "part_id", "location_id", "day_index", "opening_units", "receipts_units",
        "maintenance_consumption_units", "closing_units", "safety_stock_units",
    ])
    if plan.maintenance_plan is not None:
        (args.output_dir / "preventive_maintenance_plan.json").write_text(
            plan.maintenance_plan.model_dump_json(indent=2), encoding="utf-8",
        )
        scheduled = [row for row in plan.maintenance_plan.decisions if row.status == "scheduled"]
        write_records_csv(args.output_dir / "scheduled_maintenance_decisions.csv", scheduled)
        schedule = build_scheduled_preventive_maintenance(plan.maintenance_plan) if plan.termination_status == "optimal" else []
        (args.output_dir / "scheduled_preventive_maintenance.json").write_text(
            json.dumps([row.model_dump(mode="json") for row in schedule], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    print(f"Status={plan.termination_status}; orders={len(plan.purchase_orders)}")
    if plan.objective_total_system_cost_npv_toman is not None:
        print(f"Total system cost NPV (Toman)={plan.objective_total_system_cost_npv_toman:,.2f}")
    print(f"Wrote {args.output_dir}")


if __name__ == "__main__":
    main()
