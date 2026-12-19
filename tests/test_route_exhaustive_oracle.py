"""Independent brute-force oracle for small paired-pickup-delivery VRPTW cases."""
from functools import lru_cache
from itertools import permutations
import math

import pytest

from mepo.operations.routing import solve_vrptw


def _dist(a, b):
    return math.hypot(a["x_km"] - b["x_km"], a["y_km"] - b["y_km"])


def brute_force_objective(tasks, vehicles, depot, speed):
    """Enumerate all pair-complete route permutations and all fleet partitions."""
    n = len(tasks)
    task_index = {t["task_id"]: i for i, t in enumerate(tasks)}
    pairs = {}
    for i, task in enumerate(tasks):
        pairs.setdefault(task["pair_id"], {})[task["pair_role"]] = i
    pair_indices = list(pairs.values())
    shift_start = float(vehicles[0]["shift_start_min"])
    shift_end = float(vehicles[0]["shift_end_min"])
    capacity = float(vehicles[0]["capacity_units"])
    fixed = float(vehicles[0].get("fixed_activation_cost_toman", 0))
    per_km = float(vehicles[0].get("cost_per_km_toman", 0))
    per_hour = float(vehicles[0].get("driver_cost_per_hour_toman", 0))
    route_cost_by_mask = {}

    # Only unions of complete pairs are legal route columns.
    for pair_mask in range(1, 1 << len(pair_indices)):
        indices = []
        for p, pair in enumerate(pair_indices):
            if pair_mask & (1 << p):
                indices.extend([pair["pickup"], pair["delivery"]])
        mask = sum(1 << i for i in indices)
        best = math.inf
        for path in permutations(indices):
            position = {task_idx: k for k, task_idx in enumerate(path)}
            if any(position[pair["pickup"]] > position[pair["delivery"]] for p, pair in enumerate(pair_indices)
                   if pair_mask & (1 << p)):
                continue
            current = depot
            time = shift_start
            load = 0.0
            max_load = 0.0
            distance = 0.0
            feasible = True
            for idx in path:
                task = tasks[idx]
                leg = _dist(current, task) 
                distance += leg
                arrival = time + leg / speed * 60.0
                start = max(arrival, float(task["earliest_min"]))
                if start > float(task["latest_min"]) + 1e-9:
                    feasible = False
                    break
                load += float(task["load_delta"])
                max_load = max(max_load, load)
                if load < -1e-9 or load > capacity + 1e-9:
                    feasible = False
                    break
                time = start + float(task.get("service_min", 0))
                current = task
            if not feasible or abs(load) > 1e-9:
                continue
            return_leg = _dist(current, depot)
            distance += return_leg
            end_time = time + return_leg / speed * 60.0
            if end_time > shift_end + 1e-9:
                continue
            cost = fixed + distance * per_km + ((end_time - shift_start) / 60.0) * per_hour
            best = min(best, cost)
        if math.isfinite(best):
            route_cost_by_mask[mask] = best

    full_mask = (1 << n) - 1
    max_routes = len(vehicles)

    @lru_cache(None)
    def partition(remaining, routes_left):
        if remaining == 0:
            return 0.0
        if routes_left == 0:
            return math.inf
        first_bit = remaining & -remaining
        best = math.inf
        for route_mask, cost in route_cost_by_mask.items():
            if route_mask & first_bit and route_mask & remaining == route_mask:
                best = min(best, cost + partition(remaining ^ route_mask, routes_left - 1))
        return best

    return partition(full_mask, max_routes)


def brute_force_route_columns(tasks, vehicles, depot, speed):
    """Return the minimum-cost feasible route for every complete-pair subset."""
    from itertools import permutations
    pair_map = {}
    for index, task in enumerate(tasks):
        pair_map.setdefault(task["pair_id"], {})[task["pair_role"]] = index
    pairs = list(pair_map.values())
    shift_start = float(vehicles[0]["shift_start_min"])
    shift_end = float(vehicles[0]["shift_end_min"])
    capacity = float(vehicles[0]["capacity_units"])
    fixed = float(vehicles[0]["fixed_activation_cost_toman"])
    per_km = float(vehicles[0]["cost_per_km_toman"])
    per_hour = float(vehicles[0]["driver_cost_per_hour_toman"])
    columns = {}
    for pair_mask in range(1, 1 << len(pairs)):
        indices = []
        for p, pair in enumerate(pairs):
            if pair_mask & (1 << p):
                indices.extend([pair["pickup"], pair["delivery"]])
        best = math.inf
        for path in permutations(indices):
            position = {idx: order for order, idx in enumerate(path)}
            if any(position[pairs[p]["pickup"]] > position[pairs[p]["delivery"]]
                   for p in range(len(pairs)) if pair_mask & (1 << p)):
                continue
            current, time, load, distance = depot, shift_start, 0.0, 0.0
            feasible = True
            for idx in path:
                task = tasks[idx]
                leg = _dist(current, task)
                distance += leg
                arrival = time + leg / speed * 60.0
                start = max(arrival, float(task["earliest_min"]))
                if start > float(task["latest_min"]) + 1e-9:
                    feasible = False
                    break
                load += float(task["load_delta"])
                if load < -1e-9 or load > capacity + 1e-9:
                    feasible = False
                    break
                time = start + float(task.get("service_min", 0))
                current = task
            if not feasible or abs(load) > 1e-9:
                continue
            distance += _dist(current, depot)
            end_time = time + _dist(current, depot) / speed * 60.0
            if end_time > shift_end + 1e-9:
                continue
            cost = fixed + distance * per_km + ((end_time - shift_start) / 60.0) * per_hour
            best = min(best, cost)
        if math.isfinite(best):
            columns[frozenset(tasks[idx]["task_id"] for idx in indices)] = best
    return columns


def make_case(case_id):
    specs = {
        1: {"pairs": 2, "capacity": 1, "earliest": 480, "latest": 900, "spread": 1.0},
        2: {"pairs": 3, "capacity": 1, "earliest": 480, "latest": 1000, "spread": 1.2},
        3: {"pairs": 3, "capacity": 2, "earliest": 500, "latest": 850, "spread": 2.5},
        4: {"pairs": 2, "capacity": 2, "earliest": 820, "latest": 1000, "spread": 0.8},  # waiting dominant
        5: {"pairs": 3, "capacity": 2, "earliest": 480, "latest": 780, "spread": 3.0},  # tighter windows
        6: {"pairs": 2, "capacity": 3, "earliest": 600, "latest": 960, "spread": 4.0},
        7: {"pairs": 3, "capacity": 3, "earliest": 480, "latest": 900, "spread": 1.7},
        8: {"pairs": 3, "capacity": 1, "earliest": 700, "latest": 1050, "spread": 2.2},
    }
    spec = specs[case_id]
    tasks = []
    for i in range(spec["pairs"]):
        x = (i + 1) * spec["spread"]
        pickup_time = spec["earliest"] + i * (5 if case_id in {5, 8} else 0)
        tasks.extend([
            {"task_id": f"P{i}-PU", "task_type": "supplier_pickup", "x_km": x, "y_km": i * 0.2,
             "earliest_min": pickup_time, "latest_min": spec["latest"], "service_min": 3 + i,
             "load_units": 1, "load_delta": 1, "pair_id": f"P{i}", "pair_role": "pickup"},
            {"task_id": f"P{i}-DL", "task_type": "customer_delivery", "x_km": x + 0.25, "y_km": i * 0.2 + 0.1,
             "earliest_min": max(pickup_time, spec["earliest"] + 10), "latest_min": spec["latest"],
             "service_min": 4 + i, "load_units": 1, "load_delta": -1,
             "pair_id": f"P{i}", "pair_role": "delivery"},
        ])
    vehicles = [{"vehicle_id": f"V{k}", "capacity_units": spec["capacity"],
                 "shift_start_min": 480, "shift_end_min": 1080,
                 "fixed_activation_cost_toman": 1000,
                 "cost_per_km_toman": 10,
                 "driver_cost_per_hour_toman": 5}
                for k in range(3)]
    return tasks, vehicles, {"x_km": 0.0, "y_km": 0.0}, {"logistics": {"average_vehicle_speed_kmh": 30.0}}


@pytest.mark.parametrize("case_id", range(1, 9))
def test_dp_and_set_partitioning_match_exhaustive_oracle(case_id):
    tasks, vehicles, depot, config = make_case(case_id)
    expected = brute_force_objective(tasks, vehicles, depot, 30.0)
    actual = solve_vrptw(tasks, vehicles, depot, config, time_limit_seconds=10,
                         audit_route_columns=True)
    assert math.isfinite(expected), f"oracle case {case_id} unexpectedly infeasible"
    assert actual.status == "optimal", (case_id, actual.message)
    assert actual.objective_toman == pytest.approx(expected, abs=1e-5), case_id
    oracle_columns = brute_force_route_columns(tasks, vehicles, depot, 30.0)
    dp_columns = {frozenset(row["task_ids"]): row["cost_toman"]
                  for row in actual.diagnostics["route_columns"]}
    assert set(dp_columns) == set(oracle_columns), f"route-column coverage mismatch in case {case_id}"
    for task_set, oracle_cost in oracle_columns.items():
        assert dp_columns[task_set] == pytest.approx(oracle_cost, abs=1e-5), (case_id, sorted(task_set))
