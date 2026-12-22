"""Run a synthetic multistage spare-parts scenario-tree demonstration."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.spares import SparePartInventory, SparePartSupplierOption
from mepo.economics.stochastic_spares import CorrectiveSpareDemand, EmergencySpareSupplierOption
from mepo.economics.multistage_spares import (
    MultistageSparePlanningScenario, SpareScenarioTreeNode,
    TreeSupplierDeliveryShock, solve_multistage_spare_planning,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "0.24" / "multistage_spares_demo"


def build_scenario() -> MultistageSparePlanningScenario:
    part, loc = "OXY-FILTER", "AHVAZ-DEPOT"
    return MultistageSparePlanningScenario(
        scenario_id="MEPO-0.24-SYNTHETIC-TREE-DEMO", horizon_days=3,
        annual_discount_rate=0.12,
        nodes=[
            SpareScenarioTreeNode(node_id="ROOT-D0", day_index=0, conditional_probability=1.0,
                source_note="Common information at start of day 0; synthetic."),
            SpareScenarioTreeNode(node_id="COMMON-D1", day_index=1, parent_node_id="ROOT-D0",
                conditional_probability=1.0,
                source_note="No disruption has been revealed yet; synthetic."),
            SpareScenarioTreeNode(node_id="ON-TIME-D2", day_index=2, parent_node_id="COMMON-D1",
                conditional_probability=0.70,
                corrective_demands=[CorrectiveSpareDemand(
                    demand_id="DEMAND-ONTIME", part_id=part, location_id=loc, day_index=2,
                    quantity_units=1, source_note="Synthetic corrective maintenance demand.")],
                source_note="Regular supplier delivers on time; synthetic branch."),
            SpareScenarioTreeNode(node_id="DELAYED-D2", day_index=2, parent_node_id="COMMON-D1",
                conditional_probability=0.30,
                corrective_demands=[CorrectiveSpareDemand(
                    demand_id="DEMAND-DELAYED", part_id=part, location_id=loc, day_index=2,
                    quantity_units=1, source_note="Synthetic corrective maintenance demand.")],
                supplier_delivery_shocks=[TreeSupplierDeliveryShock(
                    supplier_id="REGULAR-A", outcome="delayed", delay_days=2,
                    source_note="Synthetic supplier disruption revealed on nominal arrival day.")],
                source_note="Regular supplier delivery is delayed; synthetic branch."),
        ],
        inventories=[SparePartInventory(part_id=part, location_id=loc, initial_on_hand_units=0,
            safety_stock_units=0, holding_cost_per_unit_day_toman=500,
            source_note="Synthetic initial stock.")],
        regular_supplier_options=[SparePartSupplierOption(
            supplier_id="REGULAR-A", part_id=part, location_id=loc, lead_time_days=2,
            unit_cost_toman=1_000, fixed_order_cost_toman=500,
            minimum_order_quantity=1, maximum_order_quantity=5,
            supplier_daily_capacity_units=5, source_note="Synthetic regular supplier.")],
        emergency_supplier_options=[EmergencySpareSupplierOption(
            supplier_id="EMERGENCY-B", part_id=part, location_id=loc, lead_time_days=0,
            unit_cost_toman=8_000, fixed_order_cost_toman=250,
            minimum_order_quantity=1, maximum_order_quantity=5,
            supplier_daily_capacity_units=5, source_note="Synthetic dependable same-day supplier.")],
        corrective_part_shortage_penalty_per_unit_toman=100_000,
        planned_part_shortage_penalty_per_unit_toman=100_000,
        safety_stock_shortfall_penalty_per_unit_toman=1_000,
        risk_aversion_lambda=0.25, cvar_confidence_level=0.80,
        time_limit_seconds=30, data_provenance="synthetic",
        data_provenance_note="All scenarios, probabilities, costs, quantities and supplier shocks are synthetic fixtures.",
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    scenario = build_scenario()
    (OUT / "multistage_spare_tree_scenario.json").write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
    result = solve_multistage_spare_planning(scenario)
    (OUT / "multistage_spare_planning_result.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    summary = {
        "termination_status": result.termination_status,
        "objective_total_system_cost_npv_toman": result.objective_total_system_cost_npv_toman,
        "expected_path_cost_npv_toman": result.expected_path_cost_npv_toman,
        "cvar_path_cost_npv_toman": result.cvar_path_cost_npv_toman,
        "non_anticipativity_enforced_by": result.non_anticipativity_enforced_by,
        "orders": [x.model_dump(mode="json") for x in result.orders],
        "leaf_costs": [x.model_dump(mode="json") for x in result.leaf_costs],
    }
    (OUT / "demo_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if result.termination_status != "optimal":
        raise SystemExit(f"Synthetic demo did not solve optimally: {result.solver_message}")
    print(f"MEPO 0.24 demo: {result.termination_status}; objective={result.objective_total_system_cost_npv_toman:,.2f} Toman")
    for order in result.orders:
        print(f"- {order.decision_type} order at {order.information_node_id}: {order.quantity_units} x {order.part_id}")
    print(f"Outputs: {OUT}")


if __name__ == "__main__":
    main()
