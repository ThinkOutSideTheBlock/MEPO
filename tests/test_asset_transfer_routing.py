from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from mepo.operations.rebalancing import GeographicRebalancingPlan, GeographicRebalancingScenario, solve_geographic_rebalancing
from mepo.operations.transfer_routing import (
    AssetTransferRoutingScenario,
    plan_asset_level_transfers,
)


def _aggregate_plan(*, units: int = 2, lane_time_hours: float = 1.0):
    scenario = GeographicRebalancingScenario.model_validate({
        "scenario_id": "routing-integration-plan",
        "equipment_category": "oxygen_concentrator",
        "horizon_periods": 2,
        "period_hours": 24,
        "initial_inventory_by_zone": {"A": units, "B": 0},
        "lanes": [{
            "lane_id": "A-B", "origin_zone_id": "A", "destination_zone_id": "B",
            "travel_time_hours": lane_time_hours, "cost_per_unit_toman": 1_000,
            "max_units_per_period": units,
        }],
        "demand": [
            {"zone_id": zone, "period": period, "demand_units": demand,
             "unmet_penalty_per_unit_toman": 100_000}
            for zone, values in {"A": [0, 0], "B": [0, units]}.items()
            for period, demand in enumerate(values, start=1)
        ],
    })
    return scenario, solve_geographic_rebalancing(scenario)


def _routing_payload(*, units: int = 2, assets=None, travel_matrix=None, vehicles=None):
    rebalancing_scenario, plan = _aggregate_plan(units=units)
    if assets is None:
        assets = [
            {
                "asset_id": f"ASSET-{index}",
                "equipment_category": "oxygen_concentrator",
                "current_zone_id": "A",
                "channel": "owned_listing" if index == 1 else "third_party_listing",
                "owner_id": None if index == 1 else "OWNER-1",
                "transfer_authorized": True,
                "vehicle_load_units": 1,
                "available_from_min": 0,
            }
            for index in range(1, units + 1)
        ]
    if vehicles is None:
        vehicles = [{
            "vehicle_id": "V-01", "capacity_units": 2,
            "shift_start_min": 480, "shift_end_min": 1020,
            "fixed_activation_cost_toman": 100,
            "cost_per_km_toman": 100,
            "driver_cost_per_hour_toman": 60,
        }]
    payload = {
        "scenario_id": "two-zone-asset-routing",
        "planning_start_date": "2026-01-01",
        "equipment_category": "oxygen_concentrator",
        "aggregate_plan": plan.model_dump(mode="json"),
        "initial_inventory_by_zone": {"A": units, "B": 0},
        "zones": [
            {"zone_id": "A", "x_km": 1, "y_km": 0},
            {"zone_id": "B", "x_km": 3, "y_km": 0},
        ],
        "lanes": [{
            "lane_id": "A-B", "origin_zone_id": "A", "destination_zone_id": "B",
            "travel_time_hours": 1, "max_units_per_period": units,
            "pickup_service_min": 10, "delivery_service_min": 10,
        }],
        "assets": assets,
        "vehicles": vehicles,
        "depot": {"location_id": "DEPOT", "x_km": 0, "y_km": 0},
        "average_vehicle_speed_kmh": 30,
        "asset_release_buffer_min": 5,
        "data_provenance": "synthetic",
        "data_provenance_note": "test fixture only",
    }
    if travel_matrix is not None:
        payload["travel_matrix"] = travel_matrix
    return payload


def test_aggregate_plan_is_mapped_to_unique_assets_and_same_vehicle_routes():
    result = plan_asset_level_transfers(_routing_payload())
    assert result.status == "optimal"
    assert result.planned_asset_moves == 2
    assert result.routed_asset_moves == 2
    assert result.unassigned_asset_moves == 0
    assert result.aggregate_lane_transfer_cost_toman == pytest.approx(2_000)
    assert result.vehicle_route_cost_toman > 0
    assert {row["asset_id"] for row in result.scheduled_transfers} == {"ASSET-1", "ASSET-2"}
    assert len({row["vehicle_id"] for row in result.scheduled_transfers}) == 1
    for move in result.scheduled_transfers:
        assert move["asset_lock_time_hours"] < move["departure_time_hours"]
        assert move["planned_arrival_time_hours"] >= move["departure_time_hours"] + 1.0


def test_routed_delivery_respects_lane_travel_time_after_pickup_service():
    result = plan_asset_level_transfers(_routing_payload(units=1))
    period = result.period_routes[0]
    stops = [stop for route in period["routes"] for stop in route["stops"]]
    pickup = next(stop for stop in stops if stop["pair_role"] == "pickup")
    delivery = next(stop for stop in stops if stop["pair_role"] == "delivery")
    assert delivery["service_start_min"] >= pickup["service_start_min"] + pickup["service_min"] + 60 - 1e-8


def test_directed_road_matrix_is_used_by_vehicle_route_solver():
    matrix = {
        "DEPOT": {"A": {"distance_km": 1, "travel_min": 7}, "B": {"distance_km": 3, "travel_min": 19}},
        "A": {"DEPOT": {"distance_km": 1, "travel_min": 8}, "B": {"distance_km": 2, "travel_min": 60}},
        "B": {"DEPOT": {"distance_km": 3, "travel_min": 21}, "A": {"distance_km": 2, "travel_min": 62}},
    }
    result = plan_asset_level_transfers(_routing_payload(units=1, travel_matrix=matrix))
    assert result.status == "optimal"
    assert result.period_routes[0]["route_travel_source"] == "provided_directed_distance_and_travel_time_matrix"
    route = result.period_routes[0]["routes"][0]
    assert route["total_travel_min"] >= 60
    assert "static deterministic directed distance/time matrix" in result.period_routes[0]["route_run_metadata"]["assumptions"]


def test_travel_matrix_requires_every_directed_arc():
    matrix = {"DEPOT": {"A": {"distance_km": 1, "travel_min": 1}}}
    with pytest.raises(ValidationError, match="missing directed arc"):
        AssetTransferRoutingScenario.model_validate(_routing_payload(units=1, travel_matrix=matrix))


def test_third_party_asset_requires_explicit_owner_authorization_for_movement():
    assets = [{
        "asset_id": "THIRD-PARTY-1", "equipment_category": "oxygen_concentrator",
        "current_zone_id": "A", "channel": "third_party_listing", "owner_id": "OWNER-1",
        "transfer_authorized": False, "vehicle_load_units": 1, "available_from_min": 0,
    }]
    result = plan_asset_level_transfers(_routing_payload(units=1, assets=assets))
    assert result.status == "infeasible"
    assert result.routed_asset_moves == 0
    assert result.unassigned_asset_moves == 1
    assert "authorization" in result.unrouted_decisions[0]["reason"]


def test_asset_that_becomes_available_after_shift_is_not_assigned():
    assets = [{
        "asset_id": "ASSET-LATE", "equipment_category": "oxygen_concentrator",
        "current_zone_id": "A", "channel": "owned_listing", "owner_id": None,
        "transfer_authorized": True, "vehicle_load_units": 1,
        "available_from_min": 2_000,
    }]
    result = plan_asset_level_transfers(_routing_payload(units=1, assets=assets))
    assert result.status == "infeasible"
    assert result.unassigned_asset_moves == 1


def test_vehicle_cannot_carry_asset_larger_than_its_capacity():
    assets = [{
        "asset_id": "ASSET-HEAVY", "equipment_category": "oxygen_concentrator",
        "current_zone_id": "A", "channel": "owned_listing", "owner_id": None,
        "transfer_authorized": True, "vehicle_load_units": 3,
        "available_from_min": 0,
    }]
    vehicles = [{
        "vehicle_id": "V-SMALL", "capacity_units": 2,
        "shift_start_min": 480, "shift_end_min": 1020,
        "fixed_activation_cost_toman": 100, "cost_per_km_toman": 100,
        "driver_cost_per_hour_toman": 60,
    }]
    result = plan_asset_level_transfers(_routing_payload(units=1, assets=assets, vehicles=vehicles))
    assert result.status == "infeasible"
    assert result.unassigned_asset_moves == 1


def test_duplicate_physical_asset_ids_are_rejected():
    assets = [{
        "asset_id": "DUPLICATE", "equipment_category": "oxygen_concentrator",
        "current_zone_id": "A", "channel": "owned_listing", "owner_id": None,
        "transfer_authorized": True, "vehicle_load_units": 1,
    } for _ in range(2)]
    with pytest.raises(ValidationError, match="asset IDs must be unique"):
        AssetTransferRoutingScenario.model_validate(_routing_payload(assets=assets))


def test_physical_asset_registry_must_reconcile_to_aggregate_inventory():
    payload = _routing_payload(units=1)
    payload["initial_inventory_by_zone"] = {"A": 2, "B": 0}
    with pytest.raises(ValidationError, match="reconcile exactly"):
        AssetTransferRoutingScenario.model_validate(payload)


def test_scheduled_transfers_expose_service_complete_arrival_for_simulation():
    from mepo.simulation.contracts import ScheduledAssetTransfer

    result = plan_asset_level_transfers(_routing_payload(units=1))
    scheduled = result.scheduled_transfers[0]
    assert scheduled["asset_lock_time_hours"] < scheduled["departure_time_hours"]
    assert scheduled["planned_arrival_time_hours"] > scheduled["departure_time_hours"]
    # The exact projection is accepted directly by the event-simulation contract.
    parsed = [ScheduledAssetTransfer.model_validate(row) for row in result.simulation_schedule]
    assert len(parsed) == 1
    assert parsed[0].planned_arrival_time_hours == scheduled["planned_arrival_time_hours"]
    assert parsed[0].asset_lock_time_hours == scheduled["asset_lock_time_hours"]


def test_two_moves_can_be_routed_across_distinct_periods_without_reusing_wrong_zone():
    # This is an adapter state-transition test, not a second optimization of
    # rental demand. It supplies two already-approved aggregate movements.
    plan = GeographicRebalancingPlan.model_validate({
        "status": "optimal", "message": "test plan",
        "objective_cost_toman": 200.0, "total_transfer_cost_toman": 200.0,
        "total_unmet_penalty_toman": 0.0, "total_holding_cost_toman": 0.0,
        "total_unmet_units": 0,
        "transfer_decisions": [
            {"lane_id": "A-B", "origin_zone_id": "A", "destination_zone_id": "B",
             "departure_period": 1, "arrival_period": 2, "travel_time_periods": 1,
             "units": 1, "total_transfer_cost_toman": 100.0},
            {"lane_id": "B-A", "origin_zone_id": "B", "destination_zone_id": "A",
             "departure_period": 2, "arrival_period": 3, "travel_time_periods": 1,
             "units": 1, "total_transfer_cost_toman": 100.0},
        ],
        "demand_outcomes": [], "inventory_balances": [],
        "units_in_transit_at_horizon": 0, "solver_gap": 0.0,
        "run_metadata": {"model_name": "test"},
    })
    payload = _routing_payload(units=1)
    payload["aggregate_plan"] = plan.model_dump(mode="json")
    payload["initial_inventory_by_zone"] = {"A": 1, "B": 0}
    payload["lanes"] = [
        {"lane_id": "A-B", "origin_zone_id": "A", "destination_zone_id": "B",
         "travel_time_hours": 1, "max_units_per_period": 1},
        {"lane_id": "B-A", "origin_zone_id": "B", "destination_zone_id": "A",
         "travel_time_hours": 1, "max_units_per_period": 1},
    ]
    payload["assets"] = [{
        "asset_id": "ASSET-ROUNDTRIP", "equipment_category": "oxygen_concentrator",
        "current_zone_id": "A", "channel": "owned_listing", "owner_id": None,
        "transfer_authorized": True, "vehicle_load_units": 1, "available_from_min": 0,
    }]
    result = plan_asset_level_transfers(payload)
    assert result.status == "optimal"
    assert result.routed_asset_moves == 2
    assert [row["origin_zone_id"] for row in result.scheduled_transfers] == ["A", "B"]


def test_routing_batch_above_exact_solver_scope_is_explicitly_unrouted():
    # The scenario validator checks exact physical inventory; a ten-unit move
    # creates twenty tasks, above the existing exact 18-task daily solver limit.
    scenario, plan = _aggregate_plan(units=10)
    payload = _routing_payload(units=10)
    payload["vehicles"][0]["capacity_units"] = 10
    result = plan_asset_level_transfers(payload)
    assert result.status == "infeasible"
    assert result.routed_asset_moves == 0
    assert result.unassigned_asset_moves == 10
    assert result.period_routes[0]["status"] == "unsupported_batch_size"


def test_zone_coordinates_reject_boolean_and_non_finite_values():
    payload = _routing_payload(units=1)
    payload["zones"][0]["x_km"] = True
    with pytest.raises(ValidationError):
        AssetTransferRoutingScenario.model_validate(payload)

    payload = _routing_payload(units=1)
    payload["zones"][0]["y_km"] = float("nan")
    with pytest.raises(ValidationError):
        AssetTransferRoutingScenario.model_validate(payload)


def test_vehicle_ids_must_be_unique_even_for_homogeneous_fleet():
    payload = _routing_payload(units=1)
    payload["vehicles"] = [payload["vehicles"][0], dict(payload["vehicles"][0])]
    with pytest.raises(ValidationError, match="vehicle IDs must be unique"):
        AssetTransferRoutingScenario.model_validate(payload)


def test_direct_route_solver_rejects_boolean_travel_matrix_metrics():
    from mepo.operations.routing import solve_vrptw

    tasks = [{
        "task_id": "TASK-1", "task_type": "supplier_pickup",
        "x_km": 1, "y_km": 0, "service_min": 0,
        "earliest_min": 0, "latest_min": 100,
        "load_units": 1, "load_delta": 1, "location_id": "A",
    }]
    vehicles = [{
        "vehicle_id": "V-1", "capacity_units": 1,
        "shift_start_min": 0, "shift_end_min": 120,
        "fixed_activation_cost_toman": 0, "cost_per_km_toman": 0,
        "driver_cost_per_hour_toman": 0,
    }]
    matrix = {
        "DEPOT": {"A": {"distance_km": True, "travel_min": 5}},
        "A": {"DEPOT": {"distance_km": 1, "travel_min": 5}},
    }
    with pytest.raises(ValueError, match="not boolean"):
        solve_vrptw(
            tasks, vehicles, {"location_id": "DEPOT", "x_km": 0, "y_km": 0},
            {"logistics": {"average_vehicle_speed_kmh": 30}},
            travel_matrix=matrix,
        )


def test_legacy_transfer_router_rejects_undeclared_dimension_capacity_and_incompatible_vehicle():
    payload = _routing_payload(units=1)
    payload["vehicles"][0]["max_payload_weight_kg"] = 20.0
    with pytest.raises(ValidationError, match="no per-asset weight/volume fields"):
        AssetTransferRoutingScenario.model_validate(payload)

    payload = _routing_payload(units=1)
    payload["vehicles"][0]["supported_equipment_categories"] = ["wheelchair"]
    with pytest.raises(ValidationError, match="not compatible with scenario equipment_category"):
        AssetTransferRoutingScenario.model_validate(payload)
