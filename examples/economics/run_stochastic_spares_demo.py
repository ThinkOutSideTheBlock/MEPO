"""Create and run a synthetic two-stage spare-parts uncertainty demonstration."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.spares import SparePartInventory, SparePartSupplierOption
from mepo.economics.stochastic_spares import (
    CorrectiveSpareDemand, EmergencySpareSupplierOption, SpareUncertaintyScenario,
    StochasticSparePlanningScenario, SupplierDeliveryShock, solve_stochastic_spare_planning,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "0.23" / "stochastic_spares_demo"


def build_scenario() -> StochasticSparePlanningScenario:
    return StochasticSparePlanningScenario(
        scenario_id="MEPO-0.23-SYNTHETIC-DEMO", horizon_days=3, annual_discount_rate=0.12,
        inventories=[SparePartInventory(
            part_id="OXY-FILTER", location_id="AHVAZ-DEPOT", initial_on_hand_units=0,
            safety_stock_units=0, holding_cost_per_unit_day_toman=2_000,
            source_note="Synthetic demo stock; not observed inventory.",
        )],
        regular_supplier_options=[SparePartSupplierOption(
            supplier_id="REGULAR-SUPPLIER-A", part_id="OXY-FILTER", location_id="AHVAZ-DEPOT",
            lead_time_days=1, unit_cost_toman=100_000, fixed_order_cost_toman=5_000,
            minimum_order_quantity=1, maximum_order_quantity=8, supplier_daily_capacity_units=8,
            source_note="Synthetic regular supplier option.",
        )],
        emergency_supplier_options=[EmergencySpareSupplierOption(
            supplier_id="EXPEDITED-SUPPLIER-B", part_id="OXY-FILTER", location_id="AHVAZ-DEPOT",
            lead_time_days=0, unit_cost_toman=300_000, fixed_order_cost_toman=10_000,
            minimum_order_quantity=1, maximum_order_quantity=8, supplier_daily_capacity_units=8,
            source_note="Synthetic emergency supplier option; assumed dependable.",
        )],
        uncertainty_scenarios=[
            SpareUncertaintyScenario(
                scenario_id="NORMAL-DELIVERY", probability=0.70,
                corrective_demands=[CorrectiveSpareDemand(
                    demand_id="CORR-001", part_id="OXY-FILTER", location_id="AHVAZ-DEPOT",
                    day_index=1, quantity_units=2,
                    source_note="Synthetic corrective demand in normal scenario.",
                )], supplier_delivery_shocks=[],
                source_note="Normal regular-supplier delivery scenario; synthetic probability.",
            ),
            SpareUncertaintyScenario(
                scenario_id="REGULAR-SUPPLIER-DELAY", probability=0.30,
                corrective_demands=[CorrectiveSpareDemand(
                    demand_id="CORR-002", part_id="OXY-FILTER", location_id="AHVAZ-DEPOT",
                    day_index=1, quantity_units=2,
                    source_note="Synthetic corrective demand in disruption scenario.",
                )], supplier_delivery_shocks=[SupplierDeliveryShock(
                    supplier_id="REGULAR-SUPPLIER-A", order_day_index=0, outcome="delayed",
                    delay_days=1, source_note="Synthetic two-day effective arrival delay.",
                )],
                source_note="Regular supplier delayed; synthetic probability.",
            ),
        ],
        planned_part_shortage_penalty_per_unit_toman=500_000,
        corrective_part_shortage_penalty_per_unit_toman=750_000,
        safety_stock_shortfall_penalty_per_unit_toman=25_000,
        risk_aversion_lambda=0.25, cvar_confidence_level=0.80,
        time_limit_seconds=30,
        data_provenance="synthetic",
        data_provenance_note="All prices, probabilities, quantities and delivery shocks are synthetic software fixtures.",
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    scenario = build_scenario()
    (OUT / "stochastic_spares_scenario.json").write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
    result = solve_stochastic_spare_planning(scenario)
    (OUT / "stochastic_spare_planning_result.json").write_text(result.model_dump_json(indent=2), encoding="utf-8")
    summary = {
        "termination_status": result.termination_status,
        "objective_total_system_cost_npv_toman": result.objective_total_system_cost_npv_toman,
        "first_stage_regular_procurement_cost_npv_toman": result.first_stage_regular_procurement_cost_npv_toman,
        "expected_recourse_cost_npv_toman": result.expected_recourse_cost_npv_toman,
        "cvar_recourse_cost_npv_toman": result.cvar_recourse_cost_npv_toman,
        "first_stage_regular_orders": [x.model_dump(mode="json") for x in result.first_stage_regular_orders],
        "scenario_recourse": [
            {"scenario_id": x.scenario_id, "probability": x.probability,
             "recourse_cost_npv_toman": x.recourse_cost_npv_toman,
             "emergency_order_units": sum(o.quantity_units for o in x.emergency_orders),
             "unmet_spare_units": sum(r.unmet_units for r in x.unmet_spare_demands)}
            for x in result.scenario_results
        ],
    }
    (OUT / "demo_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if result.termination_status != "optimal":
        raise SystemExit(f"Synthetic demo did not solve to optimality: {result.solver_message}")
    print(f"MEPO 0.23 demo: {result.termination_status}; objective={result.objective_total_system_cost_npv_toman:,.2f} Toman")
    for item in result.scenario_results:
        print(f"- {item.scenario_id}: recourse={item.recourse_cost_npv_toman:,.2f}; emergency_units={sum(x.quantity_units for x in item.emergency_orders)}")
    print(f"Outputs: {OUT}")


if __name__ == "__main__":
    main()
