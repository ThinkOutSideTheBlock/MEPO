from __future__ import annotations

import pytest
from pydantic import ValidationError

from examples.operations.build_toy_multi_category_integrated import build_scenario
from mepo.operations.integrated import IntegratedOperationsScenario, solve_integrated_operations


def _payload() -> dict:
    return build_scenario().model_dump(mode="json")


def _outcome_map(plan):
    return {
        (row.equipment_category, row.zone_id, row.period): row
        for row in plan.demand_outcomes
    }


def test_two_equipment_categories_share_one_vehicle_route_and_inventory_model():
    scenario = build_scenario()
    plan = solve_integrated_operations(scenario)

    assert plan.status == "optimal"
    assert plan.equipment_categories == ["oxygen_concentrator", "wheelchair"]
    assert plan.moved_asset_count == 2
    assert plan.total_served_units == 2
    assert plan.total_unmet_units == 0
    assert len(plan.route_selections) == 1
    route = plan.route_selections[0]
    assert route.vehicle_id == "MIXED-VAN-01"
    assert set(route.moved_asset_ids) == {"OXY-001", "WCH-001"}
    assert set(route.equipment_categories) == {"oxygen_concentrator", "wheelchair"}
    assert {stop["equipment_category"] for stop in route.stops} == {"oxygen_concentrator", "wheelchair"}
    assert {move.asset_id: move.equipment_category for move in plan.asset_moves} == {
        "OXY-001": "oxygen_concentrator",
        "WCH-001": "wheelchair",
    }
    outcomes = _outcome_map(plan)
    assert outcomes[("oxygen_concentrator", "ZONE-B", 2)].served_units == 1
    assert outcomes[("wheelchair", "ZONE-B", 2)].served_units == 1
    assert plan.run_metadata["model_version"] == "0.18.0"


def test_shared_vehicle_unit_capacity_is_not_duplicated_by_category():
    payload = _payload()
    # Both assets must be loaded before the first delivery, so the vehicle
    # cannot make two sequential round trips inside its shift to evade capacity.
    for asset in payload["assets"]:
        asset["available_until_min"] = 600.0
    payload["vehicles"][0]["capacity_units"] = 1.5
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))

    assert plan.status == "optimal"
    assert plan.moved_asset_count == 1
    assert len(plan.route_selections) == 1
    assert len(plan.route_selections[0].moved_asset_ids) == 1
    assert plan.total_served_units == 1
    assert plan.total_unmet_units == 1


def test_vehicle_period_route_allowance_is_shared_across_categories():
    payload = _payload()
    payload["max_moves_per_route"] = 1
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))

    assert plan.status == "optimal"
    # Separate one-category routes are generated, but one shared vehicle can
    # select only one route column in period 1.
    period_one_routes = [route for route in plan.route_selections if route.period == 1]
    assert len(period_one_routes) == 1
    assert plan.moved_asset_count == 1
    assert plan.total_served_units == 1
    assert plan.total_unmet_units == 1


def test_two_vehicle_routes_can_serve_two_categories_in_same_period():
    payload = _payload()
    payload["max_moves_per_route"] = 1
    payload["vehicles"].append({
        **payload["vehicles"][0], "vehicle_id": "MIXED-VAN-02",
        "fixed_activation_cost_toman": 120_000.0,
    })
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))

    assert plan.status == "optimal"
    period_one_routes = [route for route in plan.route_selections if route.period == 1]
    assert len(period_one_routes) == 2
    assert {route.vehicle_id for route in period_one_routes} == {"MIXED-VAN-01", "MIXED-VAN-02"}
    assert plan.moved_asset_count == 2
    assert plan.total_served_units == 2
    assert plan.total_unmet_units == 0


def test_shared_vehicle_weight_capacity_is_enforced_across_categories():
    payload = _payload()
    for asset in payload["assets"]:
        asset["available_until_min"] = 600.0
    payload["vehicles"][0]["max_payload_weight_kg"] = 10.0
    # Each item individually fits; the combined 13 kg payload does not.
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))

    assert plan.status == "optimal"
    assert plan.moved_asset_count == 1
    assert plan.total_served_units == 1
    assert plan.total_unmet_units == 1
    route_stops = plan.route_selections[0].stops
    assert max(float(stop["load_after_kg"]) for stop in route_stops) <= 10.0 + 1e-8


def test_shared_vehicle_volume_capacity_is_enforced_across_categories():
    payload = _payload()
    for asset in payload["assets"]:
        asset["available_until_min"] = 600.0
    payload["vehicles"][0]["max_payload_volume_m3"] = 0.5
    # Each unit fits; their combined 0.80 m3 volume does not.
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))

    assert plan.status == "optimal"
    assert plan.moved_asset_count == 1
    assert plan.total_served_units == 1
    assert plan.total_unmet_units == 1
    route_stops = plan.route_selections[0].stops
    assert max(float(stop["load_after_m3"]) for stop in route_stops) <= 0.5 + 1e-8


def test_vehicle_category_compatibility_prevents_ineligible_category_transfer():
    payload = _payload()
    payload["vehicles"][0]["supported_equipment_categories"] = ["oxygen_concentrator"]
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))

    assert plan.status == "optimal"
    assert {move.equipment_category for move in plan.asset_moves} == {"oxygen_concentrator"}
    outcomes = _outcome_map(plan)
    assert outcomes[("oxygen_concentrator", "ZONE-B", 2)].served_units == 1
    assert outcomes[("wheelchair", "ZONE-B", 2)].served_units == 0
    assert outcomes[("wheelchair", "ZONE-B", 2)].unmet_units == 1


def test_multi_category_demand_requires_explicit_category_on_every_row():
    payload = _payload()
    del payload["demand"][0]["equipment_category"]
    with pytest.raises(ValidationError, match="every demand row requires equipment_category"):
        IntegratedOperationsScenario.model_validate(payload)


def test_multi_category_initial_inventory_must_reconcile_by_category_and_zone():
    payload = _payload()
    payload["initial_inventory_by_category_zone"]["wheelchair"]["ZONE-A"] = 0
    payload["initial_inventory_by_category_zone"]["wheelchair"]["ZONE-B"] = 1
    payload["initial_inventory_by_zone"] = {"ZONE-A": 1, "ZONE-B": 1}
    with pytest.raises(ValidationError, match="must reconcile to existing physical assets"):
        IntegratedOperationsScenario.model_validate(payload)


def test_multi_category_scenario_rejects_undeclared_vehicle_category():
    payload = _payload()
    payload["vehicles"][0]["supported_equipment_categories"] = ["hospital_bed"]
    with pytest.raises(ValidationError, match="supports an undeclared equipment category"):
        IntegratedOperationsScenario.model_validate(payload)


def test_payload_dimension_mode_requires_complete_vehicle_and_asset_measurements():
    payload = _payload()
    payload["vehicles"].append({
        **payload["vehicles"][0],
        "vehicle_id": "VAN-02",
        "max_payload_weight_kg": None,
    })
    with pytest.raises(ValidationError, match="every fleet vehicle must declare max_payload_weight_kg"):
        IntegratedOperationsScenario.model_validate(payload)

    payload = _payload()
    payload["assets"][0]["vehicle_load_weight_kg"] = None
    with pytest.raises(ValidationError, match="require vehicle_load_weight_kg for transferable assets"):
        IntegratedOperationsScenario.model_validate(payload)


def test_multi_category_output_matches_published_json_schema():
    import json
    from pathlib import Path
    from jsonschema import validate

    scenario = build_scenario()
    plan = solve_integrated_operations(scenario)
    schema_path = Path("schemas/integrated_operations/integrated_operations_plan.schema.json")
    validate(plan.model_dump(mode="json"), json.loads(schema_path.read_text(encoding="utf-8")))


def test_single_category_legacy_input_remains_compatible():
    from examples.operations.build_toy_integrated_operations import build_scenario as build_legacy

    payload = build_legacy().model_dump(mode="json")
    payload.pop("equipment_categories", None)
    payload.pop("initial_inventory_by_category_zone", None)
    for demand in payload["demand"]:
        demand.pop("equipment_category", None)
    model = IntegratedOperationsScenario.model_validate(payload)
    assert model.equipment_categories == [model.equipment_category]
    assert all(row.equipment_category == model.equipment_category for row in model.demand)
    assert model.initial_inventory_by_category_zone == {
        model.equipment_category: payload["initial_inventory_by_zone"]
    }
