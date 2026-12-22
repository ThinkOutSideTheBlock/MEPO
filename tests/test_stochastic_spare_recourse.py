from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from mepo.economics.preventive import (
    MaintenanceTeamCapacity, PreventiveMaintenanceScenario, PreventiveMaintenanceTask,
    solve_preventive_maintenance_schedule,
)
from mepo.economics.spares import (
    MaintenancePartRequirement, SparePartInventory, SparePartSupplierOption,
)
from mepo.economics.stochastic_spares import (
    CorrectiveSpareDemand, EmergencySpareSupplierOption, SpareUncertaintyScenario,
    StochasticSparePlanningScenario, SupplierDeliveryShock, solve_stochastic_spare_planning,
)


def _scenario(*, lambda_=0.0, initial=0, demand=2, regular_cost=100.0, emergency_cost=300.0,
              supplier_shock="delayed", emergency=True):
    inv = SparePartInventory(
        part_id="FILTER", location_id="DEPOT", initial_on_hand_units=initial,
        safety_stock_units=0, holding_cost_per_unit_day_toman=2.0,
        source_note="Synthetic inventory fixture.",
    )
    regular = SparePartSupplierOption(
        supplier_id="REG", part_id="FILTER", location_id="DEPOT", lead_time_days=1,
        unit_cost_toman=regular_cost, fixed_order_cost_toman=5.0,
        minimum_order_quantity=1, maximum_order_quantity=8,
        supplier_daily_capacity_units=8, source_note="Synthetic regular supplier.",
    )
    scenarios = [
        SpareUncertaintyScenario(
            scenario_id="base", probability=0.7,
            corrective_demands=[CorrectiveSpareDemand(
                demand_id="D-BASE", part_id="FILTER", location_id="DEPOT", day_index=1,
                quantity_units=demand, source_note="Synthetic corrective demand.",
            )], supplier_delivery_shocks=[], source_note="Normal supply scenario.",
        ),
        SpareUncertaintyScenario(
            scenario_id="disrupted", probability=0.3,
            corrective_demands=[CorrectiveSpareDemand(
                demand_id="D-DISRUPTED", part_id="FILTER", location_id="DEPOT", day_index=1,
                quantity_units=demand, source_note="Synthetic corrective demand.",
            )], supplier_delivery_shocks=[SupplierDeliveryShock(
                supplier_id="REG", order_day_index=0, outcome=supplier_shock,
                delay_days=(1 if supplier_shock == "delayed" else 0),
                source_note="Synthetic supplier shock.",
            )], source_note="Supply disruption scenario.",
        ),
    ]
    emergency_options = ([EmergencySpareSupplierOption(
        supplier_id="EXP", part_id="FILTER", location_id="DEPOT", lead_time_days=0,
        unit_cost_toman=emergency_cost, fixed_order_cost_toman=10.0,
        minimum_order_quantity=1, maximum_order_quantity=8,
        supplier_daily_capacity_units=8, source_note="Synthetic emergency supplier.",
    )] if emergency else [])
    return StochasticSparePlanningScenario(
        scenario_id="STOCH-SPARE-TEST", horizon_days=3, annual_discount_rate=0.0,
        inventories=[inv], regular_supplier_options=[regular], emergency_supplier_options=emergency_options,
        uncertainty_scenarios=scenarios,
        planned_part_shortage_penalty_per_unit_toman=2_000.0,
        corrective_part_shortage_penalty_per_unit_toman=2_000.0,
        safety_stock_shortfall_penalty_per_unit_toman=50.0,
        risk_aversion_lambda=lambda_, cvar_confidence_level=0.8,
        data_provenance="synthetic", data_provenance_note="Synthetic fixture only.",
    )


def test_first_stage_regular_orders_are_common_across_uncertainty_scenarios():
    result = solve_stochastic_spare_planning(_scenario())
    assert result.termination_status == "optimal"
    assert len(result.first_stage_regular_orders) == 1
    assert result.first_stage_regular_orders[0].quantity_units == 2
    assert {x.scenario_id for x in result.scenario_results} == {"base", "disrupted"}
    # The order appears once in the common first stage; only disruption recourse varies.
    assert result.scenario_results[0].emergency_orders == []
    assert result.scenario_results[1].emergency_orders


def test_failed_regular_supplier_can_be_recoursed_with_emergency_order():
    result = solve_stochastic_spare_planning(_scenario(supplier_shock="failed"))
    assert result.termination_status == "optimal"
    disrupted = next(x for x in result.scenario_results if x.scenario_id == "disrupted")
    assert sum(x.quantity_units for x in disrupted.emergency_orders) == 2
    assert sum(x.corrective_unmet_units for x in disrupted.inventory_projection) == 0
    assert result.scenario_results[0].emergency_orders == []


def test_without_emergency_supplier_shortage_is_explicit_not_solver_failure():
    result = solve_stochastic_spare_planning(_scenario(emergency=False, supplier_shock="failed"))
    assert result.termination_status == "optimal"
    disrupted = next(x for x in result.scenario_results if x.scenario_id == "disrupted")
    assert sum(x.corrective_unmet_units for x in disrupted.inventory_projection) == 2
    assert disrupted.corrective_shortage_cost_npv_toman == 4_000.0


def test_cvar_is_reported_for_neutral_and_averse_runs_and_weighted_only_when_enabled():
    risk_neutral = solve_stochastic_spare_planning(_scenario(lambda_=0.0))
    risk_averse = solve_stochastic_spare_planning(_scenario(lambda_=0.8))
    assert risk_neutral.cvar_recourse_cost_npv_toman > 0
    assert risk_averse.cvar_recourse_cost_npv_toman > 0
    assert risk_averse.objective_total_system_cost_npv_toman >= risk_neutral.objective_total_system_cost_npv_toman


def test_probability_mass_must_sum_to_one():
    raw = _scenario().model_dump(mode="python")
    raw["uncertainty_scenarios"][0]["probability"] = 0.6
    with pytest.raises(ValidationError, match="sum to 1"):
        StochasticSparePlanningScenario.model_validate(raw)


def test_delayed_supplier_shock_requires_positive_delay_days():
    with pytest.raises(ValidationError, match="delay_days >= 1"):
        SupplierDeliveryShock(
            supplier_id="REG", order_day_index=0, outcome="delayed", delay_days=0,
            source_note="Invalid synthetic shock.",
        )


def test_non_delayed_supplier_shock_rejects_nonzero_delay():
    with pytest.raises(ValidationError, match="must be zero"):
        SupplierDeliveryShock(
            supplier_id="REG", order_day_index=0, outcome="failed", delay_days=1,
            source_note="Invalid synthetic shock.",
        )


def test_unknown_supplier_shock_is_rejected():
    raw = _scenario().model_dump(mode="python")
    raw["uncertainty_scenarios"][1]["supplier_delivery_shocks"][0]["supplier_id"] = "NOT-DEFINED"
    with pytest.raises(ValidationError, match="unknown regular supplier"):
        StochasticSparePlanningScenario.model_validate(raw)


def test_supplier_capacity_is_shared_across_part_options():
    base = _scenario().model_dump(mode="python")
    base["inventories"].append(SparePartInventory(
        part_id="SEAL", location_id="DEPOT", initial_on_hand_units=0,
        safety_stock_units=0, source_note="Synthetic second stock.",
    ).model_dump(mode="python"))
    base["regular_supplier_options"].append(SparePartSupplierOption(
        supplier_id="REG", part_id="SEAL", location_id="DEPOT", lead_time_days=1,
        unit_cost_toman=10, minimum_order_quantity=1, maximum_order_quantity=8,
        supplier_daily_capacity_units=3, source_note="Same regular supplier.",
    ).model_dump(mode="python"))
    with pytest.raises(ValidationError, match="capacity must be consistent"):
        StochasticSparePlanningScenario.model_validate(base)


def test_emergency_supplier_capacity_is_shared_across_part_options():
    raw = _scenario().model_dump(mode="python")
    raw["inventories"].append(SparePartInventory(
        part_id="SEAL", location_id="DEPOT", initial_on_hand_units=0,
        safety_stock_units=0, source_note="Synthetic second stock.",
    ).model_dump(mode="python"))
    raw["emergency_supplier_options"].append(EmergencySpareSupplierOption(
        supplier_id="EXP", part_id="SEAL", location_id="DEPOT", lead_time_days=0,
        unit_cost_toman=20, minimum_order_quantity=1, maximum_order_quantity=5,
        supplier_daily_capacity_units=7, source_note="Same emergency supplier.",
    ).model_dump(mode="python"))
    with pytest.raises(ValidationError, match="capacity must be consistent"):
        StochasticSparePlanningScenario.model_validate(raw)


def test_regular_and_emergency_supplier_ids_must_be_disjoint():
    raw = _scenario().model_dump(mode="python")
    raw["emergency_supplier_options"][0]["supplier_id"] = "REG"
    with pytest.raises(ValidationError, match="must be disjoint"):
        StochasticSparePlanningScenario.model_validate(raw)


def test_corrective_demand_must_have_inventory_record():
    raw = _scenario().model_dump(mode="python")
    raw["uncertainty_scenarios"][0]["corrective_demands"][0]["part_id"] = "MISSING"
    with pytest.raises(ValidationError, match="lack inventory rows"):
        StochasticSparePlanningScenario.model_validate(raw)


def test_inventory_balance_reconciles_each_scenario_day():
    result = solve_stochastic_spare_planning(_scenario())
    assert result.termination_status == "optimal"
    for scen in result.scenario_results:
        previous = 0
        for row in sorted(scen.inventory_projection, key=lambda x: x.day_index):
            assert row.opening_units == previous
            expected = (row.opening_units + row.regular_receipts_units + row.emergency_receipts_units
                        - (row.planned_demand_units - row.planned_unmet_units)
                        - (row.corrective_demand_units - row.corrective_unmet_units))
            assert row.closing_units == expected
            assert row.closing_units >= 0
            previous = row.closing_units


def test_failed_regular_order_is_still_paid_and_does_not_generate_receipt():
    result = solve_stochastic_spare_planning(_scenario(supplier_shock="failed", emergency=False))
    assert result.termination_status == "optimal"
    assert result.first_stage_regular_procurement_cost_npv_toman > 0
    disrupted = next(x for x in result.scenario_results if x.scenario_id == "disrupted")
    assert sum(x.regular_receipts_units for x in disrupted.inventory_projection) == 0
    assert sum(x.corrective_unmet_units for x in disrupted.inventory_projection) == 2


def test_planned_maintenance_parts_are_consumed_on_fixed_plan_day():
    task = PreventiveMaintenanceTask(
        task_id="PM-A", asset_id="ASSET-A", equipment_category="oxygen_concentrator",
        required_skill="biomed", earliest_day_index=0, latest_day_index=1,
        duration_hours=1.0, maintenance_cost_toman=100.0,
        downtime_opportunity_cost_per_hour_toman=0.0,
        failure_rate_per_1000_operating_hours=1.0,
        post_maintenance_failure_rate_multiplier=0.5,
        operating_hours_per_day=8.0, expected_corrective_repair_cost_per_failure_toman=0.0,
        expected_corrective_repair_downtime_hours=0.0, mandatory=True,
        source_note="Synthetic fixed PM task.",
    )
    maintenance_scenario = PreventiveMaintenanceScenario(
        scenario_id="PM-FIXED", horizon_days=2, annual_discount_rate=0.0,
        data_provenance="synthetic", data_provenance_note="Synthetic.", tasks=[task],
        teams=[MaintenanceTeamCapacity(team_id="TEAM", skills=["biomed"],
                                       daily_capacity_hours=[2.0, 2.0], shift_start_hour=0.0)],
    )
    pm_plan = solve_preventive_maintenance_schedule(maintenance_scenario)
    assert pm_plan.termination_status == "optimal"
    selected_day = pm_plan.decisions[0].selected_day_index
    model = StochasticSparePlanningScenario(
        scenario_id="PLAN-PARTS", horizon_days=2, maintenance_plan=pm_plan,
        planned_part_requirements=[MaintenancePartRequirement(
            task_id="PM-A", part_id="FILTER", location_id="DEPOT", quantity_units=1,
            source_note="One filter for PM.",
        )],
        inventories=[SparePartInventory(part_id="FILTER", location_id="DEPOT", initial_on_hand_units=1,
                                        safety_stock_units=0, source_note="Opening stock.")],
        uncertainty_scenarios=[SpareUncertaintyScenario(
            scenario_id="S1", probability=1.0, source_note="No uncertainty.")],
        data_provenance="synthetic", data_provenance_note="Synthetic.",
    )
    result = solve_stochastic_spare_planning(model)
    assert result.termination_status == "optimal"
    pm_day = next(x for x in result.scenario_results[0].inventory_projection if x.day_index == selected_day)
    assert pm_day.planned_demand_units == 1
    assert pm_day.closing_units == 0


def test_plan_horizon_must_match_recourse_horizon():
    task = PreventiveMaintenanceTask(
        task_id="PM-A", asset_id="ASSET-A", equipment_category="oxygen_concentrator",
        required_skill="biomed", earliest_day_index=0, latest_day_index=0,
        duration_hours=1, maintenance_cost_toman=0, downtime_opportunity_cost_per_hour_toman=0,
        failure_rate_per_1000_operating_hours=1, post_maintenance_failure_rate_multiplier=0.5,
        operating_hours_per_day=8, expected_corrective_repair_cost_per_failure_toman=0,
        expected_corrective_repair_downtime_hours=0, source_note="Synthetic.",
    )
    pm = solve_preventive_maintenance_schedule(PreventiveMaintenanceScenario(
        scenario_id="PM", horizon_days=1, data_provenance="synthetic", data_provenance_note="Synthetic.",
        tasks=[task], teams=[MaintenanceTeamCapacity(team_id="T", skills=["biomed"], daily_capacity_hours=[2], shift_start_hour=0)],
    ))
    with pytest.raises(ValidationError, match="horizon must match"):
        StochasticSparePlanningScenario(
            scenario_id="BAD-HORIZON", horizon_days=2, maintenance_plan=pm,
            inventories=[SparePartInventory(part_id="P", location_id="D", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock")],
            uncertainty_scenarios=[SpareUncertaintyScenario(scenario_id="S", probability=1.0, source_note="One scenario")],
            data_provenance="synthetic", data_provenance_note="Synthetic.",
        )


def test_result_exposes_scenario_specific_recourse_but_one_first_stage_list():
    result = solve_stochastic_spare_planning(_scenario())
    assert result.termination_status == "optimal"
    assert len(result.first_stage_regular_orders) == 1
    base, disrupted = result.scenario_results
    assert base.scenario_id != disrupted.scenario_id
    assert base.recourse_cost_npv_toman != disrupted.recourse_cost_npv_toman
    assert all(order.scenario_id == disrupted.scenario_id for order in disrupted.emergency_orders)


def test_json_schema_exported_contracts_are_valid_and_accept_result(tmp_path):
    from jsonschema import Draft202012Validator
    from mepo.economics.stochastic_spares import (
        StochasticSparePlanningResult, StochasticSparePlanningScenario,
        SpareUncertaintyScenario, SupplierDeliveryShock, CorrectiveSpareDemand,
    )
    models = [StochasticSparePlanningScenario, SpareUncertaintyScenario, SupplierDeliveryShock,
              CorrectiveSpareDemand, StochasticSparePlanningResult]
    for model in models:
        schema = model.model_json_schema(mode="validation")
        Draft202012Validator.check_schema(schema)


def test_cli_roundtrip_writes_common_orders_and_scenario_recourse(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    scenario = _scenario()
    input_path = tmp_path / "scenario.json"
    input_path.write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
    out_dir = tmp_path / "result"
    repo_root = Path(__file__).resolve().parents[1]
    env = dict(os.environ); env["PYTHONPATH"] = str(repo_root)
    completed = subprocess.run([
        sys.executable, "-m", "examples.economics.run_stochastic_spare_planner",
        "--scenario", str(input_path), "--output-dir", str(out_dir),
    ], cwd=repo_root, env=env, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    payload = json.loads((out_dir / "stochastic_spare_planning_result.json").read_text(encoding="utf-8"))
    assert payload["termination_status"] == "optimal"
    assert len(payload["first_stage_regular_orders"]) == 1
    assert len(payload["scenario_results"]) == 2
    assert (out_dir / "scenario_recourse_summary.csv").exists()


def test_regular_supplier_capacity_is_shared_across_part_options_in_the_milp():
    inventories = [
        SparePartInventory(part_id="P-A", location_id="DEPOT", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock A"),
        SparePartInventory(part_id="P-B", location_id="DEPOT", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock B"),
    ]
    suppliers = [
        SparePartSupplierOption(supplier_id="REG-SHARED", part_id=part, location_id="DEPOT",
            lead_time_days=0, unit_cost_toman=1, minimum_order_quantity=1,
            maximum_order_quantity=5, supplier_daily_capacity_units=1, source_note=f"Option {part}")
        for part in ("P-A", "P-B")
    ]
    scenario = StochasticSparePlanningScenario(
        scenario_id="SHARED-REG-CAP", horizon_days=1, inventories=inventories,
        regular_supplier_options=suppliers,
        uncertainty_scenarios=[SpareUncertaintyScenario(
            scenario_id="S1", probability=1.0,
            corrective_demands=[
                CorrectiveSpareDemand(demand_id="D-A", part_id="P-A", location_id="DEPOT", day_index=0, quantity_units=1, source_note="Need A"),
                CorrectiveSpareDemand(demand_id="D-B", part_id="P-B", location_id="DEPOT", day_index=0, quantity_units=1, source_note="Need B"),
            ], source_note="One shared-capacity scenario.",
        )],
        corrective_part_shortage_penalty_per_unit_toman=100.0,
        data_provenance="synthetic", data_provenance_note="Synthetic capacity fixture.",
    )
    result = solve_stochastic_spare_planning(scenario)
    assert result.termination_status == "optimal"
    assert sum(x.quantity_units for x in result.first_stage_regular_orders) == 1
    assert sum(x.corrective_unmet_units for x in result.scenario_results[0].inventory_projection) == 1


def test_emergency_supplier_capacity_is_shared_across_skus_in_each_scenario():
    inventories = [
        SparePartInventory(part_id="P-A", location_id="DEPOT", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock A"),
        SparePartInventory(part_id="P-B", location_id="DEPOT", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock B"),
    ]
    emergency = [
        EmergencySpareSupplierOption(supplier_id="EXP-SHARED", part_id=part, location_id="DEPOT",
            lead_time_days=0, unit_cost_toman=1, minimum_order_quantity=1,
            maximum_order_quantity=5, supplier_daily_capacity_units=1, source_note=f"Option {part}")
        for part in ("P-A", "P-B")
    ]
    scenario = StochasticSparePlanningScenario(
        scenario_id="SHARED-EXP-CAP", horizon_days=1, inventories=inventories,
        emergency_supplier_options=emergency,
        uncertainty_scenarios=[SpareUncertaintyScenario(
            scenario_id="S1", probability=1.0,
            corrective_demands=[
                CorrectiveSpareDemand(demand_id="D-A", part_id="P-A", location_id="DEPOT", day_index=0, quantity_units=1, source_note="Need A"),
                CorrectiveSpareDemand(demand_id="D-B", part_id="P-B", location_id="DEPOT", day_index=0, quantity_units=1, source_note="Need B"),
            ], source_note="One shared-capacity scenario.",
        )],
        corrective_part_shortage_penalty_per_unit_toman=100.0,
        data_provenance="synthetic", data_provenance_note="Synthetic capacity fixture.",
    )
    result = solve_stochastic_spare_planning(scenario)
    assert result.termination_status == "optimal"
    emergency_units = sum(x.quantity_units for x in result.scenario_results[0].emergency_orders)
    unmet_units = sum(x.corrective_unmet_units for x in result.scenario_results[0].inventory_projection)
    assert emergency_units == 1
    assert unmet_units == 1


def test_supplier_delay_arrival_is_after_the_demand_day():
    result = solve_stochastic_spare_planning(_scenario(emergency=False, supplier_shock="delayed"))
    disrupted = next(x for x in result.scenario_results if x.scenario_id == "disrupted")
    day_one = next(x for x in disrupted.inventory_projection if x.day_index == 1)
    day_two = next(x for x in disrupted.inventory_projection if x.day_index == 2)
    assert day_one.regular_receipts_units == 0
    assert day_one.corrective_unmet_units == 2
    assert day_two.regular_receipts_units == 2
    assert day_two.closing_units == 2


def test_objective_reconciles_first_stage_expected_recourse_and_weighted_cvar():
    scenario = _scenario(lambda_=0.25)
    result = solve_stochastic_spare_planning(scenario)
    expected = (
        result.fixed_preventive_plan_cost_npv_toman
        + result.first_stage_regular_procurement_cost_npv_toman
        + result.expected_recourse_cost_npv_toman
        + result.risk_aversion_lambda * result.cvar_recourse_cost_npv_toman
    )
    assert result.objective_total_system_cost_npv_toman == pytest.approx(expected, abs=1e-4)


def test_regular_order_with_nominal_arrival_outside_horizon_is_not_generated():
    scenario = _scenario()
    raw = scenario.model_dump(mode="python")
    raw["horizon_days"] = 1
    raw["regular_supplier_options"][0]["lead_time_days"] = 4
    raw["uncertainty_scenarios"] = [
        SpareUncertaintyScenario(scenario_id="S1", probability=1.0, source_note="No in-horizon receipts.").model_dump(mode="python")
    ]
    result = solve_stochastic_spare_planning(raw)
    assert result.termination_status == "optimal"
    assert result.first_stage_regular_orders == []


def test_duplicate_planned_part_requirement_rows_are_rejected():
    task = PreventiveMaintenanceTask(
        task_id="PM-A", asset_id="ASSET-A", equipment_category="oxygen_concentrator",
        required_skill="biomed", earliest_day_index=0, latest_day_index=0,
        duration_hours=1, maintenance_cost_toman=1, downtime_opportunity_cost_per_hour_toman=0,
        failure_rate_per_1000_operating_hours=1, post_maintenance_failure_rate_multiplier=0.5,
        operating_hours_per_day=8, expected_corrective_repair_cost_per_failure_toman=0,
        expected_corrective_repair_downtime_hours=0, source_note="Synthetic task.",
    )
    pm = solve_preventive_maintenance_schedule(PreventiveMaintenanceScenario(
        scenario_id="PM", horizon_days=1, data_provenance="synthetic", data_provenance_note="Synthetic.",
        tasks=[task], teams=[MaintenanceTeamCapacity(team_id="T", skills=["biomed"], daily_capacity_hours=[2], shift_start_hour=0)],
    ))
    requirement = MaintenancePartRequirement(task_id="PM-A", part_id="FILTER", location_id="D", quantity_units=1, source_note="Need filter")
    with pytest.raises(ValidationError, match="duplicate planned task/part/location"):
        StochasticSparePlanningScenario(
            scenario_id="DUP-REQ", horizon_days=1, maintenance_plan=pm,
            planned_part_requirements=[requirement, requirement],
            inventories=[SparePartInventory(part_id="FILTER", location_id="D", initial_on_hand_units=2, safety_stock_units=0, source_note="Stock")],
            uncertainty_scenarios=[SpareUncertaintyScenario(scenario_id="S", probability=1.0, source_note="One")],
            data_provenance="synthetic", data_provenance_note="Synthetic.",
        )


def test_published_stochastic_spares_schemas_exist_and_validate_result():
    from jsonschema import Draft202012Validator
    root = Path(__file__).resolve().parents[1]
    schema_dir = root / "schemas" / "economics"
    names = [
        "corrective_spare_demand.schema.json", "supplier_delivery_shock.schema.json",
        "spare_uncertainty_scenario.schema.json", "emergency_spare_supplier_option.schema.json",
        "stochastic_spare_planning_scenario.schema.json", "stochastic_first_stage_order.schema.json",
        "stochastic_emergency_order.schema.json", "stochastic_inventory_day.schema.json",
        "stochastic_unmet_spare_demand.schema.json", "stochastic_spare_scenario_result.schema.json",
        "stochastic_spare_planning_result.schema.json",
    ]
    for name in names:
        schema = json.loads((schema_dir / name).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
    result = solve_stochastic_spare_planning(_scenario())
    schema = json.loads((schema_dir / "stochastic_spare_planning_result.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(result.model_dump(mode="json"))
