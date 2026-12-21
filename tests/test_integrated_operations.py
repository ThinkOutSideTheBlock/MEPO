from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import json

import pytest
from jsonschema import validate

from examples.operations.build_toy_integrated_operations import build_scenario
from mepo.simulation.contracts import ScheduledAssetTransfer
from mepo.operations.routing import solve_vrptw
from mepo.operations.integrated import (
    IntegratedOperationsScenario,
    solve_integrated_operations,
)


def _scenario_payload() -> dict:
    return build_scenario().model_dump(mode="json")


def _set_demand(payload: dict, zone: str, period: int, units: int, *, penalty: float = 2_000_000,
                duration: int = 1) -> None:
    for row in payload["demand"]:
        if row["zone_id"] == zone and row["period"] == period:
            row["demand_units"] = units
            row["unmet_penalty_per_unit_toman"] = penalty
            row["rental_duration_periods"] = duration
            return
    raise AssertionError("demand row not found")


def test_joint_model_prefers_existing_asset_transfer_over_new_purchase() -> None:
    result = solve_integrated_operations(build_scenario())
    assert result.status == "optimal"
    assert result.purchased_asset_count == 0
    assert result.moved_asset_count == 1
    assert result.total_served_units == 1
    assert result.total_unmet_units == 0
    assert result.asset_moves[0].asset_id == "OXY-OWNED-EXISTING-001"
    assert result.asset_moves[0].origin_zone_id == "ZONE-A"
    assert result.asset_moves[0].destination_zone_id == "ZONE-B"
    assert result.simulation_schedule[0]["asset_lock_time_hours"] < result.simulation_schedule[0]["departure_time_hours"]
    assert result.simulation_schedule[0]["departure_time_hours"] < result.simulation_schedule[0]["planned_arrival_time_hours"]
    ScheduledAssetTransfer.model_validate(result.simulation_schedule[0])
    assert result.objective_cost_toman == pytest.approx(
        result.purchase_cost_toman + result.vehicle_route_cost_toman
        + result.non_vehicle_transfer_cost_toman + result.unmet_penalty_toman
    )
    assert result.run_metadata["model_version"] == "0.15.0"


def test_purchase_candidate_is_jointly_selected_when_no_transfer_lane_exists() -> None:
    payload = _scenario_payload()
    payload["lanes"] = []
    _set_demand(payload, "ZONE-B", 1, 1, penalty=2_000_000)
    _set_demand(payload, "ZONE-B", 2, 0, penalty=2_000_000)
    payload["assets"] = [payload["assets"][0], payload["assets"][1]]
    payload["assets"][1]["initial_zone_id"] = "ZONE-B"
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.purchased_asset_count == 1
    assert result.purchase_decisions[0].asset_id == "OXY-OWNED-CANDIDATE-001"
    assert result.total_served_units == 1
    assert result.total_unmet_units == 0
    assert result.moved_asset_count == 0


def test_rental_duration_blocks_asset_transfer_until_occupancy_ends() -> None:
    payload = _scenario_payload()
    payload["assets"] = payload["assets"][:1]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 1, "ZONE-B": 0}
    _set_demand(payload, "ZONE-A", 1, 1, penalty=2_000_000, duration=2)
    _set_demand(payload, "ZONE-B", 2, 1, penalty=2_000_000, duration=1)
    payload["lanes"][0]["non_vehicle_transfer_cost_per_asset_toman"] = 10_000_000
    payload["vehicles"][0]["fixed_activation_cost_toman"] = 10_000_000
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.moved_asset_count == 0
    outcomes = {(row.zone_id, row.period): row for row in result.demand_outcomes}
    assert outcomes[("ZONE-A", 1)].served_units == 1
    assert outcomes[("ZONE-B", 2)].unmet_units == 1


def test_owner_shared_transfer_limit_applies_across_assets_in_one_route() -> None:
    payload = _scenario_payload()
    payload["assets"] = []
    for i in range(2):
        payload["assets"].append({
            "asset_id": f"OXY-3P-{i+1}", "equipment_category": "oxygen_concentrator",
            "initial_zone_id": "ZONE-A", "channel": "third_party_listing", "owner_id": "OWNER-X",
            "platform_net_contribution_per_rental_toman": 0.0,
            "transfer_authorized": True, "vehicle_load_units": 1.0,
            "available_from_min": 0, "purchase_candidate": False,
            "available_from_period": 1, "purchase_cost_toman": 0,
        })
    payload["initial_inventory_by_zone"] = {"ZONE-A": 2, "ZONE-B": 0}
    _set_demand(payload, "ZONE-B", 2, 2, penalty=2_000_000)
    payload["owner_transfer_capacity_per_period"] = {"OWNER-X": 1}
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.moved_asset_count == 1
    outcomes = {(row.zone_id, row.period): row for row in result.demand_outcomes}
    assert outcomes[("ZONE-B", 2)].served_units == 1
    assert outcomes[("ZONE-B", 2)].unmet_units == 1


def test_multi_period_asset_can_move_again_only_from_updated_zone() -> None:
    payload = _scenario_payload()
    payload["horizon_periods"] = 4
    payload["assets"] = payload["assets"][:1]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 1, "ZONE-B": 0}
    payload["lanes"] = [
        payload["lanes"][0],
        {
            "lane_id": "B-TO-A", "origin_zone_id": "ZONE-B", "destination_zone_id": "ZONE-A",
            "travel_time_hours": 1.0, "max_units_per_period": 1,
            "pickup_service_min": 10.0, "delivery_service_min": 15.0,
            "non_vehicle_transfer_cost_per_asset_toman": 100_000,
        },
    ]
    payload["demand"] = [
        {"zone_id": zone, "period": period, "demand_units": 1 if (zone, period) in {("ZONE-B", 2), ("ZONE-A", 4)} else 0,
         "unmet_penalty_per_unit_toman": 2_000_000, "rental_duration_periods": 1}
        for zone in ("ZONE-A", "ZONE-B") for period in (1, 2, 3, 4)
    ]
    payload["max_movement_options_per_period"] = 4
    payload["max_moves_per_route"] = 1
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.moved_asset_count == 2
    assert [(move.origin_zone_id, move.destination_zone_id, move.period) for move in result.asset_moves] == [
        ("ZONE-A", "ZONE-B", 1), ("ZONE-B", "ZONE-A", 3)
    ]
    final_balance = next(row for row in result.asset_balances if row.period == 5)
    assert final_balance.zone_id == "ZONE-A"
    assert result.total_served_units == 2


def test_small_instance_matches_independent_three_policy_enumeration() -> None:
    """Independent oracle: no move, buy, or move existing asset.

    This tiny instance has one destination demand and three economically
    distinct ways to cover it. The exact best route cost is taken from the
    separately tested single-vehicle VRPTW route column; the integrated
    decision is then checked against exhaustive policy enumeration.
    """
    scenario = build_scenario()
    result = solve_integrated_operations(scenario)
    asset = next(row for row in scenario.assets if row.asset_id == "OXY-OWNED-EXISTING-001")
    lane = scenario.lanes[0]
    origin = next(row for row in scenario.zones if row.zone_id == lane.origin_zone_id)
    destination = next(row for row in scenario.zones if row.zone_id == lane.destination_zone_id)
    pair_id = "ORACLE-MOVE"
    tasks = [
        {
            "task_id": "ORACLE-PICKUP", "task_type": "supplier_pickup",
            "x_km": origin.x_km, "y_km": origin.y_km, "service_min": lane.pickup_service_min,
            "earliest_min": scenario.vehicles[0].shift_start_min,
            "latest_min": scenario.vehicles[0].shift_end_min - lane.pickup_service_min,
            "load_units": asset.vehicle_load_units, "load_delta": asset.vehicle_load_units,
            "pair_id": pair_id, "pair_role": "pickup", "location_id": origin.zone_id,
            "asset_id": asset.asset_id,
        },
        {
            "task_id": "ORACLE-DELIVERY", "task_type": "supplier_return",
            "x_km": destination.x_km, "y_km": destination.y_km, "service_min": lane.delivery_service_min,
            "earliest_min": scenario.vehicles[0].shift_start_min,
            "latest_min": scenario.vehicles[0].shift_end_min,
            "load_units": asset.vehicle_load_units, "load_delta": -asset.vehicle_load_units,
            "pair_id": pair_id, "pair_role": "delivery", "location_id": destination.zone_id,
            "asset_id": asset.asset_id,
            "min_elapsed_after_pair_pickup_min": lane.travel_time_hours * 60.0,
        },
    ]
    travel_matrix = {
        origin_id: {destination_id: arc.model_dump(mode="json") for destination_id, arc in destinations.items()}
        for origin_id, destinations in scenario.travel_matrix.items()
    }
    route_oracle = solve_vrptw(
        tasks, [scenario.vehicles[0].model_dump(mode="json")], scenario.depot.model_dump(mode="json"),
        {"logistics": {"average_vehicle_speed_kmh": scenario.average_vehicle_speed_kmh}},
        travel_matrix=travel_matrix,
    )
    assert route_oracle.status == "optimal"
    no_service_cost = 2_000_000.0
    purchase_cost = 1_400_000.0
    transfer_policy_cost = float(route_oracle.objective_toman) + float(lane.non_vehicle_transfer_cost_per_asset_toman)
    # Exhaustively compare the three feasible one-unit policies: leave unmet,
    # purchase at the destination, or move the existing physical asset.
    enumerated = min(no_service_cost, purchase_cost, transfer_policy_cost)
    assert result.objective_cost_toman == pytest.approx(enumerated, abs=1e-5)


def test_excessive_candidate_route_universe_is_rejected() -> None:
    payload = _scenario_payload()
    payload["max_movement_options_per_period"] = 1
    with pytest.raises(ValueError, match="candidate asset-lane movement options exceed"):
        IntegratedOperationsScenario.model_validate(payload)


def test_integrated_output_matches_published_json_schema() -> None:
    scenario = build_scenario()
    result = solve_integrated_operations(scenario)
    schema_path = Path("schemas/integrated_operations/integrated_operations_plan.schema.json")
    validate(result.model_dump(mode="json"), json.loads(schema_path.read_text(encoding="utf-8")))


def test_integrated_scenario_rejects_missing_zone_period_demand() -> None:
    payload = _scenario_payload()
    payload["demand"].pop()
    with pytest.raises(ValueError, match="explicitly cover every zone-period"):
        IntegratedOperationsScenario.model_validate(payload)


def test_two_asset_transfers_can_share_one_vehicle_route_column() -> None:
    payload = _scenario_payload()
    payload["assets"] = [payload["assets"][0], {
        **payload["assets"][0], "asset_id": "OXY-OWNED-EXISTING-002"
    }]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 2, "ZONE-B": 0}
    _set_demand(payload, "ZONE-B", 2, 2, penalty=2_000_000)
    payload["lanes"][0]["max_units_per_period"] = 2
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.moved_asset_count == 2
    assert len(result.route_selections) == 1
    assert result.route_selections[0].vehicle_id == "VAN-01"
    assert len(result.route_selections[0].moved_asset_ids) == 2
    assert result.total_served_units == 2
    assert result.total_unmet_units == 0


def test_asset_released_mid_period_is_not_used_for_period_opening_demand() -> None:
    payload = _scenario_payload()
    payload["assets"] = [payload["assets"][0]]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 1, "ZONE-B": 0}
    payload["assets"][0]["available_from_min"] = 600.0
    payload["lanes"] = []
    _set_demand(payload, "ZONE-A", 1, 1, penalty=2_000_000)
    _set_demand(payload, "ZONE-B", 2, 0, penalty=2_000_000)
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    outcomes = {(row.zone_id, row.period): row for row in result.demand_outcomes}
    assert outcomes[("ZONE-A", 1)].served_units == 0
    assert outcomes[("ZONE-A", 1)].unmet_units == 1
    day_one_balance = next(row for row in result.asset_balances if row.period == 1)
    assert day_one_balance.present_in_zone is True
    assert day_one_balance.available_for_new_rental is False
    assert result.total_served_units == 0


def test_existing_asset_cannot_declare_purchase_availability_period() -> None:
    payload = _scenario_payload()
    payload["assets"][0]["available_from_period"] = 2
    with pytest.raises(ValueError, match="only applicable to purchase candidates"):
        IntegratedOperationsScenario.model_validate(payload)


def test_integrated_time_limit_is_shared_by_route_generation_and_master() -> None:
    payload = _scenario_payload()
    payload["time_limit_seconds"] = 1e-8
    with pytest.raises(TimeoutError, match="time limit"):
        solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))


def test_positive_solver_gap_is_not_reported_as_exact_global_optimum(monkeypatch) -> None:
    import mepo.operations.integrated as integrated_module

    original_milp = integrated_module.milp

    def with_nonzero_gap(*args, **kwargs):
        result = original_milp(*args, **kwargs)
        result.mip_gap = 0.01
        return result

    monkeypatch.setattr(integrated_module, "milp", with_nonzero_gap)
    payload = _scenario_payload()
    payload["mip_rel_gap"] = 0.05
    result = integrated_module.solve_integrated_operations(
        IntegratedOperationsScenario.model_validate(payload)
    )
    assert result.status == "optimal"
    assert "not a proof of the exact mathematical optimum" in result.run_metadata["optimality_scope"]


def test_ids_containing_internal_separator_still_produce_unique_route_tasks() -> None:
    payload = _scenario_payload()
    payload["assets"][0]["asset_id"] = "OXY::ASSET::001"
    payload["lanes"][0]["lane_id"] = "LANE::A-TO-B"
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.moved_asset_count == 1
    assert result.asset_moves[0].asset_id == "OXY::ASSET::001"
    assert result.asset_moves[0].lane_id == "LANE::A-TO-B"


def test_end_of_horizon_balance_preserves_rental_tail_occupation() -> None:
    payload = _scenario_payload()
    payload["assets"] = [payload["assets"][0]]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 1, "ZONE-B": 0}
    payload["lanes"] = []
    _set_demand(payload, "ZONE-A", 2, 1, duration=3)
    _set_demand(payload, "ZONE-B", 2, 0)
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    terminal = next(row for row in result.asset_balances if row.period == 3)
    assert terminal.present_in_zone is True
    assert terminal.occupied_by_rental is True
    assert terminal.available_for_new_rental is False


def test_opening_rental_blocks_asset_until_declared_first_free_period() -> None:
    payload = _scenario_payload()
    payload["horizon_periods"] = 3
    payload["assets"] = [payload["assets"][0]]
    payload["assets"][0]["initial_occupied_until_period"] = 2
    payload["initial_inventory_by_zone"] = {"ZONE-A": 1, "ZONE-B": 0}
    payload["demand"] = [
        {
            "zone_id": zone, "period": period,
            "demand_units": 1 if (zone, period) == ("ZONE-B", 3) else 0,
            "unmet_penalty_per_unit_toman": 2_000_000,
            "rental_duration_periods": 1,
        }
        for period in range(1, 4) for zone in ("ZONE-A", "ZONE-B")
    ]
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.moved_asset_count == 1
    assert result.asset_moves[0].period == 2
    assert result.total_served_units == 1
    period_one = next(row for row in result.asset_balances if row.period == 1)
    assert period_one.occupied_by_rental is True
    assert period_one.available_for_new_rental is False


def test_purchase_candidate_cannot_have_preexisting_opening_rental() -> None:
    payload = _scenario_payload()
    payload["assets"][1]["initial_occupied_until_period"] = 2
    with pytest.raises(ValueError, match="purchase candidates cannot carry an opening in-progress rental"):
        IntegratedOperationsScenario.model_validate(payload)


def test_route_column_generation_rejects_incomplete_optimal_task_set(monkeypatch) -> None:
    from types import SimpleNamespace
    import mepo.operations.integrated as integrated_module

    def malformed_route(*args, **kwargs):
        return SimpleNamespace(status="optimal", routes=[{"stops": []}], objective_toman=0.0)

    monkeypatch.setattr(integrated_module, "solve_vrptw", malformed_route)
    with pytest.raises(RuntimeError, match="incomplete movement task set"):
        integrated_module.solve_integrated_operations(build_scenario())


def test_missing_solver_gap_with_positive_requested_gap_is_not_exact(monkeypatch) -> None:
    import mepo.operations.integrated as integrated_module

    original_milp = integrated_module.milp

    def without_gap(*args, **kwargs):
        result = original_milp(*args, **kwargs)
        result.mip_gap = None
        return result

    monkeypatch.setattr(integrated_module, "milp", without_gap)
    payload = _scenario_payload()
    payload["mip_rel_gap"] = 0.05
    result = integrated_module.solve_integrated_operations(
        IntegratedOperationsScenario.model_validate(payload)
    )
    assert result.status == "optimal"
    assert "not a proof of the exact mathematical optimum" in result.run_metadata["optimality_scope"]


def test_net_contribution_changes_purchase_vs_third_party_choice_and_allows_negative_net_cost() -> None:
    payload = _scenario_payload()
    payload["lanes"] = []
    payload["assets"] = [
        {
            "asset_id": "THIRD-PARTY-001", "equipment_category": payload["equipment_category"],
            "initial_zone_id": "ZONE-B", "channel": "third_party_listing", "owner_id": "OWNER-1",
            "platform_net_contribution_per_rental_toman": 300_000.0,
            "transfer_authorized": False, "vehicle_load_units": 1.0,
        },
        {
            "asset_id": "OWNED-PURCHASE-001", "equipment_category": payload["equipment_category"],
            "initial_zone_id": "ZONE-B", "channel": "owned_listing", "owner_id": None,
            "platform_net_contribution_per_rental_toman": 450_000.0,
            "transfer_authorized": True, "vehicle_load_units": 1.0,
            "purchase_candidate": True, "available_from_period": 1,
            "purchase_cost_toman": 200_000.0,
        },
    ]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 0, "ZONE-B": 1}
    payload["owner_transfer_capacity_per_period"] = {}
    payload["demand"] = [
        {
            "zone_id": zone, "period": period,
            "demand_units": 1 if (zone, period) == ("ZONE-B", 1) else 0,
            "unmet_penalty_per_unit_toman": 2_000_000.0,
            "rental_duration_periods": 1,
        }
        for period in (1, 2) for zone in ("ZONE-A", "ZONE-B")
    ]
    scenario = IntegratedOperationsScenario.model_validate(payload)

    third_party_preferred = solve_integrated_operations(scenario)
    assert third_party_preferred.status == "optimal"
    assert third_party_preferred.purchased_asset_count == 0
    assert third_party_preferred.platform_service_contribution_toman == pytest.approx(300_000.0)
    assert third_party_preferred.objective_cost_toman == pytest.approx(-300_000.0)

    lower_3p = scenario.model_dump(mode="json")
    lower_3p["assets"][0]["platform_net_contribution_per_rental_toman"] = 100_000.0
    owned_preferred = solve_integrated_operations(IntegratedOperationsScenario.model_validate(lower_3p))
    assert owned_preferred.status == "optimal"
    assert owned_preferred.purchased_asset_count == 1
    assert owned_preferred.platform_service_contribution_toman == pytest.approx(450_000.0)
    assert owned_preferred.purchase_cost_toman == pytest.approx(200_000.0)
    assert owned_preferred.objective_cost_toman == pytest.approx(-250_000.0)


def test_exclusive_availability_end_rejects_pickup_finishing_at_boundary() -> None:
    payload = _scenario_payload()
    payload["assets"] = [payload["assets"][0]]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 1, "ZONE-B": 0}
    payload["assets"][0]["available_from_min"] = payload["vehicles"][0]["shift_start_min"]
    payload["assets"][0]["available_until_min"] = (
        payload["vehicles"][0]["shift_start_min"] + payload["lanes"][0]["pickup_service_min"]
    )
    _set_demand(payload, "ZONE-A", 1, 0)
    _set_demand(payload, "ZONE-B", 2, 1, penalty=2_000_000)

    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))

    assert result.status == "optimal"
    assert result.moved_asset_count == 0
    outcomes = {(row.zone_id, row.period): row for row in result.demand_outcomes}
    assert outcomes[("ZONE-B", 2)].served_units == 0
    assert outcomes[("ZONE-B", 2)].unmet_units == 1


def test_heterogeneous_fleet_selects_vehicle_specific_feasible_route() -> None:
    payload = _scenario_payload()
    payload["vehicles"] = [
        {
            "vehicle_id": "SMALL-VAN", "capacity_units": 0.5,
            "shift_start_min": 480, "shift_end_min": 1080,
            "fixed_activation_cost_toman": 1_000,
            "cost_per_km_toman": 1_000, "driver_cost_per_hour_toman": 1_000,
        },
        {
            "vehicle_id": "LARGE-VAN", "capacity_units": 2.0,
            "shift_start_min": 480, "shift_end_min": 1080,
            "fixed_activation_cost_toman": 10_000,
            "cost_per_km_toman": 10_000, "driver_cost_per_hour_toman": 50_000,
        },
    ]
    result = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert result.status == "optimal"
    assert result.moved_asset_count == 1
    assert result.asset_moves[0].vehicle_id == "LARGE-VAN"
    assert {route.vehicle_id for route in result.route_selections} == {"LARGE-VAN"}
