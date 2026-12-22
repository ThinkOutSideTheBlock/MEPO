from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from examples.economics.run_multistage_spares_demo import build_scenario
from mepo.economics.multistage_spares import (
    MultistageSparePlanningScenario, SpareScenarioTreeNode,
    TreeSupplierDeliveryShock, solve_multistage_spare_planning,
)


def test_multistage_demo_solves_and_uses_branch_specific_recourse():
    result = solve_multistage_spare_planning(build_scenario())
    assert result.termination_status == "optimal"
    regular = [x for x in result.orders if x.decision_type == "regular"]
    emergency = [x for x in result.orders if x.decision_type == "emergency"]
    # One day-0 node exists, so its regular order is common to both leaves.
    assert len(regular) == 1
    assert regular[0].information_node_id == "ROOT-D0"
    # The on-time leaf needs no expedite; only the revealed delayed branch does.
    assert emergency
    assert {x.information_node_id for x in emergency} == {"DELAYED-D2"}
    assert {x.leaf_node_id for x in result.leaf_costs} == {"ON-TIME-D2", "DELAYED-D2"}
    assert sum(x.probability for x in result.leaf_costs) == pytest.approx(1.0)


def test_multistage_expected_cost_and_cvar_reconcile_to_objective():
    result = solve_multistage_spare_planning(build_scenario())
    assert result.objective_total_system_cost_npv_toman == pytest.approx(
        result.expected_path_cost_npv_toman + result.risk_aversion_lambda * result.cvar_path_cost_npv_toman,
        rel=1e-7, abs=1e-5,
    )


def test_information_node_probability_is_product_of_conditional_probabilities():
    result = solve_multistage_spare_planning(build_scenario())
    assert result.node_probabilities["ROOT-D0"] == pytest.approx(1.0)
    assert result.node_probabilities["COMMON-D1"] == pytest.approx(1.0)
    assert result.node_probabilities["ON-TIME-D2"] == pytest.approx(0.70)
    assert result.node_probabilities["DELAYED-D2"] == pytest.approx(0.30)


def test_tree_rejects_child_probabilities_that_do_not_sum_to_one():
    payload = build_scenario().model_dump(mode="json")
    payload["nodes"][-1]["conditional_probability"] = 0.25
    with pytest.raises(ValidationError, match="must sum to 1"):
        MultistageSparePlanningScenario.model_validate(payload)


def test_tree_rejects_leaf_before_end_of_horizon():
    payload = build_scenario().model_dump(mode="json")
    payload["nodes"] = payload["nodes"][:2]
    with pytest.raises(ValidationError, match="every leaf must terminate"):
        MultistageSparePlanningScenario.model_validate(payload)


def test_tree_rejects_day_gap_between_parent_and_child():
    payload = build_scenario().model_dump(mode="json")
    payload["nodes"][1]["day_index"] = 2
    with pytest.raises(ValidationError, match="advance exactly one day"):
        MultistageSparePlanningScenario.model_validate(payload)


def test_tree_shock_must_reference_known_regular_supplier():
    payload = build_scenario().model_dump(mode="json")
    payload["nodes"][-1]["supplier_delivery_shocks"][0]["supplier_id"] = "UNKNOWN"
    with pytest.raises(ValidationError, match="unknown regular supplier"):
        MultistageSparePlanningScenario.model_validate(payload)


def test_tree_shock_day_applies_to_nominal_due_date_only():
    payload = build_scenario().model_dump(mode="json")
    # Keep one path and reveal a supplier shock on day 1 even though the
    # day-0 order is not due until day 2. It must not affect that order.
    payload["nodes"] = payload["nodes"][:3]
    payload["nodes"][1]["supplier_delivery_shocks"] = [{
        "supplier_id": "REGULAR-A", "outcome": "failed", "delay_days": 0,
        "source_note": "Synthetic day-1 event, before the order's day-2 due date.",
    }]
    payload["nodes"][2]["conditional_probability"] = 1.0
    payload["nodes"][2]["corrective_demands"] = [{
        "demand_id": "DEMAND-D2", "part_id": "OXY-FILTER", "location_id": "AHVAZ-DEPOT",
        "day_index": 2, "quantity_units": 1, "source_note": "Synthetic corrective need.",
    }]
    scenario = MultistageSparePlanningScenario.model_validate(payload)
    result = solve_multistage_spare_planning(scenario)
    assert result.termination_status == "optimal"
    day2 = [x for x in result.inventory_projection if x.node_id == "ON-TIME-D2"]
    assert day2[0].regular_receipts_units >= 1


def test_nonanticipativity_is_structural_not_scenario_copy_based():
    scenario = build_scenario()
    result = solve_multistage_spare_planning(scenario)
    assert "one decision-variable set per information-tree node" in result.non_anticipativity_enforced_by
    assert len([o for o in result.orders if o.decision_type == "regular" and o.order_day_index == 0]) <= 1


def test_inventory_projection_conserves_stock_on_each_branch():
    result = solve_multistage_spare_planning(build_scenario())
    rows = {(x.node_id, x.part_id, x.location_id): x for x in result.inventory_projection}
    for row in result.inventory_projection:
        expected = row.opening_units + row.regular_receipts_units + row.emergency_receipts_units
        expected -= row.planned_demand_units - row.planned_unmet_units
        expected -= row.corrective_demand_units - row.corrective_unmet_units
        assert row.closing_units == expected


def test_regular_order_decision_is_shared_by_all_descendants_of_root():
    result = solve_multistage_spare_planning(build_scenario())
    root_orders = [o for o in result.orders if o.information_node_id == "ROOT-D0"]
    assert all(o.order_day_index == 0 for o in root_orders)
    assert len(root_orders) == 1


def test_supplier_daily_capacity_is_shared_across_skus_at_each_information_node():
    payload = build_scenario().model_dump(mode="json")
    payload["inventories"].append({
        "part_id": "OXY-BATTERY", "location_id": "AHVAZ-DEPOT", "initial_on_hand_units": 0,
        "safety_stock_units": 0, "holding_cost_per_unit_day_toman": 0,
        "source_note": "Synthetic second SKU.",
    })
    payload["regular_supplier_options"][0]["supplier_daily_capacity_units"] = 1
    payload["regular_supplier_options"].append({
        "supplier_id": "REGULAR-A", "part_id": "OXY-BATTERY", "location_id": "AHVAZ-DEPOT",
        "lead_time_days": 2, "unit_cost_toman": 1_100, "fixed_order_cost_toman": 500,
        "minimum_order_quantity": 1, "maximum_order_quantity": 5,
        "supplier_daily_capacity_units": 1, "source_note": "Same supplier shared capacity.",
    })
    payload["emergency_supplier_options"].append({
        "supplier_id": "EMERGENCY-B", "part_id": "OXY-BATTERY", "location_id": "AHVAZ-DEPOT",
        "lead_time_days": 0, "unit_cost_toman": 8_500, "fixed_order_cost_toman": 250,
        "minimum_order_quantity": 1, "maximum_order_quantity": 5,
        "supplier_daily_capacity_units": 5, "source_note": "Synthetic same-day supplier.",
    })
    for node in payload["nodes"][-2:]:
        node["corrective_demands"].append({
            "demand_id": f"BATTERY-{node['node_id']}", "part_id": "OXY-BATTERY",
            "location_id": "AHVAZ-DEPOT", "day_index": 2, "quantity_units": 1,
            "source_note": "Synthetic second-SKU demand.",
        })
    result = solve_multistage_spare_planning(payload)
    assert result.termination_status == "optimal"
    root_regular = [o for o in result.orders if o.decision_type == "regular" and o.information_node_id == "ROOT-D0"]
    assert sum(o.quantity_units for o in root_regular) <= 1


def test_failed_supplier_order_does_not_receipt_on_nominal_day():
    payload = build_scenario().model_dump(mode="json")
    payload["nodes"][-1]["supplier_delivery_shocks"][0]["outcome"] = "failed"
    payload["nodes"][-1]["supplier_delivery_shocks"][0]["delay_days"] = 0
    scenario = MultistageSparePlanningScenario.model_validate(payload)
    result = solve_multistage_spare_planning(scenario)
    assert result.termination_status == "optimal"
    delayed_projection = next(x for x in result.inventory_projection if x.node_id == "DELAYED-D2")
    assert delayed_projection.regular_receipts_units == 0
    assert delayed_projection.emergency_receipts_units >= 1


def test_fixed_preventive_plan_cost_is_included_once_on_each_leaf_path():
    from mepo.economics.preventive import PreventiveMaintenancePlan
    payload = build_scenario().model_dump(mode="python")
    payload["maintenance_plan"] = PreventiveMaintenancePlan(
        scenario_id="fixed-pm", horizon_days=3, termination_status="optimal",
        objective_total_expected_cost_npv_toman=12_345.0, mip_gap=0.0,
        planned_task_count=0, deferred_task_count=0, total_expected_failures=0.0,
        total_scheduled_downtime_hours=0.0, decisions=[], candidate_evaluations=[],
        limitations=[], data_provenance="synthetic", data_provenance_note="synthetic fixed plan",
        input_hash="a" * 64, run_metadata={},
    )
    result = solve_multistage_spare_planning(payload)
    assert result.termination_status == "optimal"
    assert result.fixed_preventive_plan_cost_npv_toman == pytest.approx(12_345.0)
    assert all(x.total_path_cost_npv_toman >= 12_345.0 for x in result.leaf_costs)


def test_multistage_cli_writes_json_and_csv_outputs(tmp_path):
    import subprocess
    import sys
    source = Path(__file__).resolve().parents[1] / "data" / "synthetic" / "multistage_spares" / "multistage_spare_tree_scenario.json"
    out = tmp_path / "multistage-cli"
    proc = subprocess.run([
        sys.executable, "-m", "examples.economics.run_multistage_spare_planner",
        "--scenario", str(source), "--output-dir", str(out),
    ], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    result = json.loads((out / "multistage_spare_planning_result.json").read_text())
    assert result["termination_status"] == "optimal"
    assert (out / "node_orders.csv").exists()
    assert (out / "open_orders_carried_forward.csv").exists()
    assert (out / "node_inventory_projection.csv").exists()
    assert (out / "leaf_path_costs.csv").exists()


def test_published_multistage_schemas_validate_schema_and_demo_result():
    from jsonschema import Draft202012Validator
    root = Path(__file__).resolve().parents[1]
    schema_dir = root / "schemas" / "economics"
    for path in schema_dir.glob("multistage_*.schema.json"):
        Draft202012Validator.check_schema(json.loads(path.read_text()))
    result_schema = json.loads((schema_dir / "multistage_spare_planning_result.schema.json").read_text())
    result = json.loads((root / "outputs" / "0.24" / "multistage_spares_demo" / "multistage_spare_planning_result.json").read_text())
    Draft202012Validator(result_schema).validate(result)


def test_inventory_projection_reports_open_order_pipeline_by_information_node():
    result = solve_multistage_spare_planning(build_scenario())
    projections = {x.node_id: x for x in result.inventory_projection}
    assert projections["ROOT-D0"].regular_in_transit_units == 1
    assert projections["COMMON-D1"].regular_in_transit_units == 1
    assert projections["ON-TIME-D2"].regular_receipts_units == 1
    assert projections["ON-TIME-D2"].regular_in_transit_units == 0
    assert projections["DELAYED-D2"].regular_receipts_units == 0
    assert projections["DELAYED-D2"].regular_in_transit_units == 1


def test_existing_open_order_is_counted_as_receipt_and_not_reordered():
    payload = build_scenario().model_dump(mode="json")
    payload["initial_open_orders"] = [{
        "order_id": "PO-ALREADY-ISSUED", "order_type": "regular", "supplier_id": "REGULAR-A",
        "part_id": "OXY-FILTER", "location_id": "AHVAZ-DEPOT", "quantity_units": 1,
        "nominal_arrival_day_index": 2, "status": "pending", "expected_arrival_day_index": 2,
        "source_note": "Synthetic pre-horizon committed purchase order.",
    }]
    # Existing PO is sufficient for the on-time path; keep corrective need in both branches.
    payload["regular_supplier_options"] = []
    payload["emergency_supplier_options"] = []
    for node in payload["nodes"]:
        node["supplier_delivery_shocks"] = []
    scenario = MultistageSparePlanningScenario.model_validate(payload)
    result = solve_multistage_spare_planning(scenario)
    assert result.termination_status == "optimal"
    assert result.orders == []
    assert result.open_orders_carried_forward[0].order_id == "PO-ALREADY-ISSUED"
    ontime = next(x for x in result.inventory_projection if x.node_id == "ON-TIME-D2")
    assert ontime.regular_receipts_units == 1
    assert ontime.corrective_unmet_units == 0


def test_pending_open_regular_order_can_be_delayed_after_replan_root():
    payload = build_scenario().model_dump(mode="json")
    payload["regular_supplier_options"] = []
    payload["emergency_supplier_options"] = []
    payload["initial_open_orders"] = [{
        "order_id": "PO-OPEN", "order_type": "regular", "supplier_id": "REGULAR-A",
        "part_id": "OXY-FILTER", "location_id": "AHVAZ-DEPOT", "quantity_units": 1,
        "nominal_arrival_day_index": 1, "status": "pending", "expected_arrival_day_index": 1,
        "source_note": "Synthetic open purchase order carried into rolling horizon.",
    }]
    # Re-root a 3-day tree with a branch at the open order's nominal arrival day.
    payload["nodes"] = [
        {"node_id": "TODAY", "day_index": 0, "parent_node_id": None, "conditional_probability": 1.0,
         "corrective_demands": [], "supplier_delivery_shocks": [], "source_note": "Replan root."},
        {"node_id": "ARRIVAL-OK", "day_index": 1, "parent_node_id": "TODAY", "conditional_probability": 0.5,
         "corrective_demands": [], "supplier_delivery_shocks": [], "source_note": "On-time open PO."},
        {"node_id": "ARRIVAL-DELAYED", "day_index": 1, "parent_node_id": "TODAY", "conditional_probability": 0.5,
         "corrective_demands": [], "supplier_delivery_shocks":[{"supplier_id":"REGULAR-A","outcome":"delayed","delay_days":1,"source_note":"Synthetic delayed delivery."}], "source_note": "Delayed open PO."},
        {"node_id": "END-OK", "day_index": 2, "parent_node_id": "ARRIVAL-OK", "conditional_probability": 1.0,
         "corrective_demands": [], "supplier_delivery_shocks": [], "source_note": "End on-time path."},
        {"node_id": "END-DELAYED", "day_index": 2, "parent_node_id": "ARRIVAL-DELAYED", "conditional_probability": 1.0,
         "corrective_demands": [], "supplier_delivery_shocks": [], "source_note": "End delayed path."},
    ]
    scenario = MultistageSparePlanningScenario.model_validate(payload)
    result = solve_multistage_spare_planning(scenario)
    assert result.termination_status == "optimal"
    rows = {x.node_id: x for x in result.inventory_projection}
    assert rows["ARRIVAL-OK"].regular_receipts_units == 1
    assert rows["ARRIVAL-DELAYED"].regular_in_transit_units == 1
    assert rows["END-DELAYED"].regular_receipts_units == 1
    assert rows["END-DELAYED"].regular_in_transit_units == 0


def test_failed_open_order_is_not_received_or_kept_in_pipeline():
    payload = build_scenario().model_dump(mode="json")
    payload["initial_open_orders"] = [{
        "order_id": "PO-FAILED", "order_type": "regular", "supplier_id": "REGULAR-A",
        "part_id": "OXY-FILTER", "location_id": "AHVAZ-DEPOT", "quantity_units": 2,
        "nominal_arrival_day_index": 1, "status": "failed", "expected_arrival_day_index": None,
        "source_note": "Synthetic failed open order.",
    }]
    payload["regular_supplier_options"] = []
    payload["emergency_supplier_options"] = []
    payload["nodes"] = payload["nodes"][:2] + [{
        "node_id": "DAY2", "day_index": 2, "parent_node_id": "COMMON-D1", "conditional_probability": 1.0,
        "corrective_demands": [], "supplier_delivery_shocks": [], "source_note": "Final day.",
    }]
    scenario = MultistageSparePlanningScenario.model_validate(payload)
    result = solve_multistage_spare_planning(scenario)
    assert result.termination_status == "optimal"
    row = next(x for x in result.inventory_projection if x.node_id == "DAY2")
    assert row.regular_receipts_units == 0
    assert row.regular_in_transit_units == 0
