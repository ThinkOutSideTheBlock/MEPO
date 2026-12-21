from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest
from jsonschema import validate

from examples.operations.build_toy_multi_category_integrated import build_scenario
from mepo.operations.integrated import IntegratedOperationsScenario, solve_integrated_operations


def _multi_trip_payload() -> dict:
    payload = build_scenario().model_dump(mode="json")
    payload["scenario_id"] = "synthetic_multi_trip_shared_fleet_0_17"
    payload["max_moves_per_route"] = 1
    payload["max_trips_per_vehicle_period"] = 2
    payload["max_trip_schedule_columns_per_vehicle_period"] = 100
    payload["vehicles"][0]["depot_turnaround_min"] = 30.0
    payload["vehicles"][0]["driver_rest_between_trips_min"] = 15.0
    return payload


def test_vehicle_completes_two_sequential_trips_in_one_period() -> None:
    scenario = IntegratedOperationsScenario.model_validate(_multi_trip_payload())
    plan = solve_integrated_operations(scenario)

    assert plan.status == "optimal"
    assert plan.total_served_units == 2
    assert plan.total_unmet_units == 0
    assert plan.moved_asset_count == 2
    assert len(plan.route_selections) == 1

    route = plan.route_selections[0]
    assert route.trip_count == 2
    assert [trip.trip_number for trip in route.trips] == [1, 2]
    first, second = route.trips
    assert second.departure_min == pytest.approx(
        first.return_min
        + scenario.vehicles[0].depot_turnaround_min
        + scenario.vehicles[0].driver_rest_between_trips_min
    )
    assert second.return_min <= scenario.vehicles[0].shift_end_min
    assert {move.trip_number for move in plan.asset_moves} == {1, 2}
    assert {stop["trip_number"] for stop in route.stops} == {1, 2}


def test_multi_trip_vehicle_activation_cost_is_charged_once_per_day() -> None:
    scenario = IntegratedOperationsScenario.model_validate(_multi_trip_payload())
    plan = solve_integrated_operations(scenario)
    route = plan.route_selections[0]
    vehicle = scenario.vehicles[0]
    total_distance = sum(trip.total_distance_km for trip in route.trips)
    final_return = route.trips[-1].return_min
    expected = (
        vehicle.fixed_activation_cost_toman
        + total_distance * vehicle.cost_per_km_toman
        + (final_return - vehicle.shift_start_min) / 60.0 * vehicle.driver_cost_per_hour_toman
    )
    assert route.route_cost_toman == pytest.approx(expected)
    assert plan.vehicle_route_cost_toman == pytest.approx(expected)


def test_default_single_trip_contract_is_backward_compatible() -> None:
    payload = _multi_trip_payload()
    payload["max_trips_per_vehicle_period"] = 1
    scenario = IntegratedOperationsScenario.model_validate(payload)
    plan = solve_integrated_operations(scenario)
    assert plan.status == "optimal"
    assert all(route.trip_count == 1 for route in plan.route_selections)
    assert plan.moved_asset_count == 1
    assert plan.total_unmet_units == 1


def test_shift_end_prevents_a_second_trip_that_cannot_return_before_close() -> None:
    payload = _multi_trip_payload()
    payload["vehicles"][0]["shift_end_min"] = 700.0
    scenario = IntegratedOperationsScenario.model_validate(payload)
    plan = solve_integrated_operations(scenario)
    assert plan.status == "optimal"
    assert plan.moved_asset_count == 1
    assert sum(route.trip_count for route in plan.route_selections) == 1
    assert all(trip.return_min <= 700.0 for route in plan.route_selections for trip in route.trips)


def test_schedule_column_cap_rejects_incomplete_universe_instead_of_claiming_optimality() -> None:
    payload = _multi_trip_payload()
    payload["max_trip_schedule_columns_per_vehicle_period"] = 1
    scenario = IntegratedOperationsScenario.model_validate(payload)
    with pytest.raises(ValueError, match="schedule universe exceeds"):
        solve_integrated_operations(scenario)


def test_route_selection_output_matches_published_schema() -> None:
    scenario = IntegratedOperationsScenario.model_validate(_multi_trip_payload())
    plan = solve_integrated_operations(scenario)
    schema_path = Path("schemas/integrated_operations/integrated_route_selection.schema.json")
    validate(plan.route_selections[0].model_dump(mode="json"), json.loads(schema_path.read_text(encoding="utf-8")))


def test_asset_moves_preserve_trip_number_and_simulation_schedule_link() -> None:
    scenario = IntegratedOperationsScenario.model_validate(_multi_trip_payload())
    plan = solve_integrated_operations(scenario)
    move_by_id = {move.transfer_id: move for move in plan.asset_moves}
    assert len(move_by_id) == len(plan.simulation_schedule) == 2
    for row in plan.simulation_schedule:
        move = move_by_id[row["transfer_id"]]
        assert row["trip_number"] == move.trip_number
        assert row["vehicle_id"] == move.vehicle_id
        assert row["period"] == move.period
