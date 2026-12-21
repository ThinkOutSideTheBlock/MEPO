import csv
from pathlib import Path

from mepo.operations.routing import solve_vrptw
from mepo.operations.task_generation import generate_daily_tasks

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"


def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_vrptw_serves_every_task_within_windows(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    confirmed_rentals = read_csv("confirmed_rentals.csv")
    tasks = generate_daily_tasks(confirmed_rentals, assets, locations,
                                 config["logistics"]["planning_date"])
    vehicles = read_csv("vehicles.csv")
    for row in vehicles:
        for field in ["capacity_units", "fixed_activation_cost_toman", "cost_per_km_toman", "driver_cost_per_hour_toman"]:
            row[field] = float(row[field])
        for field in ["shift_start_min", "shift_end_min"]:
            row[field] = int(row[field])

    solution = solve_vrptw(tasks, vehicles, locations["DEPOT"], config)
    assert solution.status == "optimal", solution.message
    served = [stop["task_id"] for route in solution.routes for stop in route["stops"]]
    assert sorted(served) == sorted(t["task_id"] for t in tasks)
    assert len(served) == len(set(served))
    task_lookup = {t["task_id"]: t for t in tasks}
    pair_routes = {}
    for route_index, route in enumerate(solution.routes):
        for stop_index, stop in enumerate(route["stops"]):
            if stop.get("pair_id"):
                pair_routes.setdefault(stop["pair_id"], []).append((route_index, stop_index, stop["pair_role"]))
    for pair_id, members in pair_routes.items():
        assert len(members) == 2, pair_id
        assert members[0][0] == members[1][0], pair_id
        roles = {member[2]: member[1] for member in members}
        assert roles["pickup"] < roles["delivery"], pair_id

    shift_start, shift_end = 480, 1020
    depot = locations["DEPOT"]
    speed = config["logistics"]["average_vehicle_speed_kmh"]
    for route in solution.routes:
        assert route["max_load_units"] <= route["capacity_units"]
        assert all(-1e-8 <= stop["load_after_units"] <= route["capacity_units"] + 1e-8
                   for stop in route["stops"])
        assert abs(route["stops"][-1]["load_after_units"]) < 1e-8
        previous = None
        previous_departure = None
        for index, stop in enumerate(route["stops"]):
            task = task_lookup[stop["task_id"]]
            start = stop["service_start_min"]
            assert task["earliest_min"] - 1e-5 <= start <= task["latest_min"] + 1e-5
            if previous is None:
                dx, dy = depot["x_km"] - task["x_km"], depot["y_km"] - task["y_km"]
                travel_min = ((dx * dx + dy * dy) ** 0.5) / speed * 60
                assert start + 1e-3 >= shift_start + travel_min
            else:
                dx = previous["x_km"] - task["x_km"]
                dy = previous["y_km"] - task["y_km"]
                travel_min = ((dx * dx + dy * dy) ** 0.5) / speed * 60
                assert start + 1e-3 >= previous_departure + travel_min
            previous = task
            previous_departure = start + task["service_min"]
        dx, dy = previous["x_km"] - depot["x_km"], previous["y_km"] - depot["y_km"]
        return_min = ((dx * dx + dy * dy) ** 0.5) / speed * 60
        assert previous_departure + return_min <= shift_end + 1e-3


def test_signed_load_flow_allows_multiple_sequential_pairs_with_small_vehicle():
    # Four one-unit bookings are moved one at a time. The sum of positive
    # pickup deltas is 4, but simultaneous physical load never exceeds 1.
    tasks = []
    for i, x in enumerate((1.0, 2.0, 3.0, 4.0), start=1):
        pair = f"P{i}"
        tasks.extend([
            {"task_id": f"P{i}-PU", "task_type": "supplier_pickup", "x_km": x, "y_km": 0,
             "earliest_min": 480, "latest_min": 900, "service_min": 1,
             "load_units": 1, "load_delta": 1, "pair_id": pair, "pair_role": "pickup"},
            {"task_id": f"P{i}-DL", "task_type": "customer_delivery", "x_km": x + 0.1, "y_km": 0,
             "earliest_min": 480, "latest_min": 900, "service_min": 1,
             "load_units": 1, "load_delta": -1, "pair_id": pair, "pair_role": "delivery"},
        ])
    vehicles = [{"vehicle_id": "V1", "capacity_units": 1, "shift_start_min": 480,
                 "shift_end_min": 1000, "fixed_activation_cost_toman": 100,
                 "cost_per_km_toman": 1, "driver_cost_per_hour_toman": 1}]
    result = solve_vrptw(tasks, vehicles, {"x_km": 0, "y_km": 0},
                         {"logistics": {"average_vehicle_speed_kmh": 60}})
    assert result.status == "optimal", result.message
    assert len(result.routes) == 1
    assert result.routes[0]["max_load_units"] == 1
    assert len(result.routes[0]["stops"]) == 8


def test_routing_rejects_unbalanced_pair_load_delta():
    import pytest
    tasks = [
        {"task_id": "A-PU", "task_type": "supplier_pickup", "x_km": 1, "y_km": 0,
         "earliest_min": 480, "latest_min": 900, "service_min": 1,
         "load_units": 2, "load_delta": 2, "pair_id": "A", "pair_role": "pickup"},
        {"task_id": "A-DL", "task_type": "customer_delivery", "x_km": 2, "y_km": 0,
         "earliest_min": 480, "latest_min": 900, "service_min": 1,
         "load_units": 1, "load_delta": -1, "pair_id": "A", "pair_role": "delivery"},
    ]
    vehicles = [{"vehicle_id": "V1", "capacity_units": 5, "shift_start_min": 480,
                 "shift_end_min": 1000, "fixed_activation_cost_toman": 0,
                 "cost_per_km_toman": 0, "driver_cost_per_hour_toman": 0}]
    with pytest.raises(ValueError, match="must sum to zero"):
        solve_vrptw(tasks, vehicles, {"x_km": 0, "y_km": 0},
                    {"logistics": {"average_vehicle_speed_kmh": 30}})


def test_hand_calculated_two_stop_route_cost_and_provenance():
    """Toy instance: 4 km, 4 paid minutes, 100 activation => 144 Toman."""
    tasks = [
        {
            "task_id": "TOY-PU", "task_type": "supplier_pickup",
            "x_km": 1.0, "y_km": 0.0, "service_min": 0,
            "earliest_min": 0, "latest_min": 20,
            "load_units": 1, "load_delta": 1,
            "pair_id": "TOY", "pair_role": "pickup",
        },
        {
            "task_id": "TOY-DL", "task_type": "customer_delivery",
            "x_km": 2.0, "y_km": 0.0, "service_min": 0,
            "earliest_min": 0, "latest_min": 20,
            "load_units": 1, "load_delta": -1,
            "pair_id": "TOY", "pair_role": "delivery",
        },
    ]
    vehicles = [{
        "vehicle_id": "TOY-V1", "capacity_units": 1,
        "shift_start_min": 0, "shift_end_min": 60,
        "fixed_activation_cost_toman": 100,
        "cost_per_km_toman": 10,
        "driver_cost_per_hour_toman": 60,
    }]
    result = solve_vrptw(
        tasks, vehicles, {"location_id": "DEPOT", "x_km": 0, "y_km": 0},
        {"logistics": {"average_vehicle_speed_kmh": 60}},
    )
    assert result.status == "optimal", result.message
    # depot->pickup = 1 km; pickup->delivery = 1 km; delivery->depot = 2 km.
    # At 60 km/h, 4 km takes 4 min = 1/15 hour; driver charge = 4 Toman.
    # Total = 100 activation + 40 distance + 4 paid-shift = 144.
    assert abs(result.objective_toman - 144.0) <= 1e-6
    assert result.run_metadata["optimality_scope"] == "set_partitioning_over_dp_generated_route_columns"
    assert len(result.run_metadata["input_hash"]) == 64
    assert len(result.run_metadata["config_hash"]) == 64
    assert "input_payload_for_hash" not in (result.diagnostics or {})


def test_infeasible_input_result_still_has_provenance_metadata():
    tasks = [{
        "task_id": "OVERSIZE", "task_type": "supplier_pickup",
        "x_km": 1, "y_km": 0, "service_min": 0,
        "earliest_min": 0, "latest_min": 20,
        "load_units": 2, "load_delta": 2,
    }]
    vehicles = [{
        "vehicle_id": "V1", "capacity_units": 1, "shift_start_min": 0,
        "shift_end_min": 60, "fixed_activation_cost_toman": 0,
        "cost_per_km_toman": 0, "driver_cost_per_hour_toman": 0,
    }]
    result = solve_vrptw(tasks, vehicles, {"x_km": 0, "y_km": 0},
                         {"logistics": {"average_vehicle_speed_kmh": 30}})
    assert result.status == "infeasible"
    assert len(result.run_metadata["input_hash"]) == 64
    assert result.run_metadata["optimality_scope"] == "input_task_exceeds_vehicle_capacity"


def test_paired_transfer_route_enforces_minimum_elapsed_lane_time():
    tasks = [
        {
            "task_id": "MOVE-PU", "task_type": "supplier_pickup", "location_id": "A",
            "x_km": 1, "y_km": 0, "service_min": 5,
            "earliest_min": 0, "latest_min": 20,
            "load_units": 1, "load_delta": 1, "pair_id": "MOVE", "pair_role": "pickup",
        },
        {
            "task_id": "MOVE-DL", "task_type": "supplier_return", "location_id": "B",
            "x_km": 2, "y_km": 0, "service_min": 5,
            "earliest_min": 0, "latest_min": 100,
            "load_units": 1, "load_delta": -1, "pair_id": "MOVE", "pair_role": "delivery",
            "min_elapsed_after_pair_pickup_min": 60,
        },
    ]
    vehicles = [{
        "vehicle_id": "V1", "capacity_units": 1, "shift_start_min": 0,
        "shift_end_min": 120, "fixed_activation_cost_toman": 0,
        "cost_per_km_toman": 0, "driver_cost_per_hour_toman": 0,
    }]
    result = solve_vrptw(
        tasks, vehicles, {"location_id": "DEPOT", "x_km": 0, "y_km": 0},
        {"logistics": {"average_vehicle_speed_kmh": 60}},
    )
    assert result.status == "optimal"
    stops = result.routes[0]["stops"]
    pickup = next(stop for stop in stops if stop["task_id"] == "MOVE-PU")
    delivery = next(stop for stop in stops if stop["task_id"] == "MOVE-DL")
    assert delivery["service_start_min"] >= pickup["service_start_min"] + pickup["service_min"] + 60 - 1e-8


def test_paired_transfer_route_is_infeasible_when_lane_minimum_exceeds_shift():
    tasks = [
        {
            "task_id": "MOVE-PU", "task_type": "supplier_pickup", "location_id": "A",
            "x_km": 1, "y_km": 0, "service_min": 5,
            "earliest_min": 0, "latest_min": 20,
            "load_units": 1, "load_delta": 1, "pair_id": "MOVE", "pair_role": "pickup",
        },
        {
            "task_id": "MOVE-DL", "task_type": "supplier_return", "location_id": "B",
            "x_km": 2, "y_km": 0, "service_min": 5,
            "earliest_min": 0, "latest_min": 55,
            "load_units": 1, "load_delta": -1, "pair_id": "MOVE", "pair_role": "delivery",
            "min_elapsed_after_pair_pickup_min": 60,
        },
    ]
    vehicles = [{
        "vehicle_id": "V1", "capacity_units": 1, "shift_start_min": 0,
        "shift_end_min": 60, "fixed_activation_cost_toman": 0,
        "cost_per_km_toman": 0, "driver_cost_per_hour_toman": 0,
    }]
    result = solve_vrptw(
        tasks, vehicles, {"location_id": "DEPOT", "x_km": 0, "y_km": 0},
        {"logistics": {"average_vehicle_speed_kmh": 60}},
    )
    assert result.status == "infeasible"


def test_minimum_elapsed_pair_time_is_only_valid_on_paired_delivery():
    import pytest
    from pydantic import ValidationError

    task = {
        "task_id": "MOVE-PU", "task_type": "supplier_pickup", "location_id": "A",
        "x_km": 1, "y_km": 0, "service_min": 5,
        "earliest_min": 0, "latest_min": 20,
        "load_units": 1, "load_delta": 1, "pair_id": "MOVE", "pair_role": "pickup",
        "min_elapsed_after_pair_pickup_min": 60,
    }
    with pytest.raises(ValidationError, match="only on a paired delivery"):
        solve_vrptw(
            [task], [], {"location_id": "DEPOT", "x_km": 0, "y_km": 0},
            {"logistics": {"average_vehicle_speed_kmh": 60}},
        )


def test_routing_requires_explicit_payload_weight_on_every_task_when_vehicle_has_weight_cap():
    import pytest

    tasks = [{
        "task_id": "WEIGHT-PU", "task_type": "supplier_pickup",
        "x_km": 1, "y_km": 0, "service_min": 0,
        "earliest_min": 0, "latest_min": 20,
        "load_units": 1, "load_delta": 1,
    }]
    vehicles = [{
        "vehicle_id": "V1", "capacity_units": 2, "shift_start_min": 0,
        "shift_end_min": 60, "fixed_activation_cost_toman": 0,
        "cost_per_km_toman": 0, "driver_cost_per_hour_toman": 0,
        "max_payload_weight_kg": 20,
    }]
    with pytest.raises(ValueError, match="requires explicit load_delta_kg"):
        solve_vrptw(
            tasks, vehicles, {"x_km": 0, "y_km": 0},
            {"logistics": {"average_vehicle_speed_kmh": 30}},
        )


def test_routing_requires_explicit_payload_volume_on_every_task_when_vehicle_has_volume_cap():
    import pytest

    tasks = [{
        "task_id": "VOLUME-PU", "task_type": "supplier_pickup",
        "x_km": 1, "y_km": 0, "service_min": 0,
        "earliest_min": 0, "latest_min": 20,
        "load_units": 1, "load_delta": 1,
    }]
    vehicles = [{
        "vehicle_id": "V1", "capacity_units": 2, "shift_start_min": 0,
        "shift_end_min": 60, "fixed_activation_cost_toman": 0,
        "cost_per_km_toman": 0, "driver_cost_per_hour_toman": 0,
        "max_payload_volume_m3": 1.0,
    }]
    with pytest.raises(ValueError, match="requires explicit load_delta_m3"):
        solve_vrptw(
            tasks, vehicles, {"x_km": 0, "y_km": 0},
            {"logistics": {"average_vehicle_speed_kmh": 30}},
        )


def test_category_restricted_route_requires_category_and_rejects_unsupported_task():
    import pytest

    base_task = {
        "task_id": "CAT-PU", "task_type": "supplier_pickup",
        "x_km": 1, "y_km": 0, "service_min": 0,
        "earliest_min": 0, "latest_min": 20,
        "load_units": 1, "load_delta": 1,
    }
    vehicle = [{
        "vehicle_id": "WHEELCHAIR-VAN", "capacity_units": 2, "shift_start_min": 0,
        "shift_end_min": 60, "fixed_activation_cost_toman": 0,
        "cost_per_km_toman": 0, "driver_cost_per_hour_toman": 0,
        "supported_equipment_categories": ["wheelchair"],
    }]
    with pytest.raises(ValueError, match="requires equipment_category"):
        solve_vrptw(
            [base_task], vehicle, {"x_km": 0, "y_km": 0},
            {"logistics": {"average_vehicle_speed_kmh": 30}},
        )

    task = {**base_task, "equipment_category": "oxygen_concentrator"}
    with pytest.raises(ValueError, match="incompatible with route task categories"):
        solve_vrptw(
            [task], vehicle, {"x_km": 0, "y_km": 0},
            {"logistics": {"average_vehicle_speed_kmh": 30}},
        )
