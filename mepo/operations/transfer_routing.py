"""Asset-level vehicle routing adapter for aggregate geographic transfer plans.

This module converts MEPO 0.12 aggregate zone-period transfer decisions into
physical-asset pickup/delivery pairs and solves a daily homogeneous-fleet
VRPTW with the existing exact small-instance route-column generator.

The routing layer is deliberately bounded: one category, 24-hour planning
periods, one daily route batch per period, at most nine moved assets (18 tasks)
per batch, and one homogeneous vehicle type. A static directed travel matrix
may be supplied; otherwise Euclidean distance / average speed is used.
"""
from __future__ import annotations

from datetime import date
from math import isfinite
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

from mepo.operations.rebalancing import GeographicRebalancingPlan
from mepo.operations.routing import solve_vrptw
from mepo.schemas import (
    FiniteFloat, LocationInput, NonNegativeFinite, PositiveFinite, VehicleInput,
    build_run_metadata, stable_payload_hash,
)


class RoutingContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class TransferRoutingZone(RoutingContract):
    zone_id: str = Field(min_length=1)
    x_km: FiniteFloat
    y_km: FiniteFloat


class TransferRoutingLane(RoutingContract):
    lane_id: str = Field(min_length=1)
    origin_zone_id: str = Field(min_length=1)
    destination_zone_id: str = Field(min_length=1)
    travel_time_hours: PositiveFinite
    max_units_per_period: StrictInt = Field(gt=0)
    pickup_service_min: NonNegativeFinite = 10.0
    delivery_service_min: NonNegativeFinite = 10.0

    @model_validator(mode="after")
    def validate_lane(self):
        if self.origin_zone_id == self.destination_zone_id:
            raise ValueError("transfer routing lane origin and destination must differ")
        return self


class TransferRoutingAsset(RoutingContract):
    """One unique physical unit, not one Listing row."""

    asset_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    current_zone_id: str = Field(min_length=1)
    channel: Literal["owned_listing", "third_party_listing"]
    owner_id: str | None = None
    transfer_authorized: StrictBool
    vehicle_load_units: PositiveFinite = 1.0
    # Minutes from the planning horizon's start; end is exclusive.
    available_from_min: NonNegativeFinite = 0.0
    available_until_min: NonNegativeFinite | None = None

    @model_validator(mode="after")
    def validate_asset(self):
        if self.owner_id is not None and not self.owner_id.strip():
            raise ValueError("owner_id must be null or a non-blank identifier")
        if self.channel == "owned_listing":
            if self.owner_id is not None:
                raise ValueError("owned physical asset must not have owner_id")
            if not self.transfer_authorized:
                raise ValueError("owned physical asset must have internal transfer authorization")
        else:
            if self.owner_id is None:
                raise ValueError("third-party physical asset requires owner_id")
        if self.available_until_min is not None and self.available_until_min <= self.available_from_min:
            raise ValueError("available_until_min must be later than available_from_min")
        return self


class TransferTravelArc(RoutingContract):
    distance_km: NonNegativeFinite
    travel_min: NonNegativeFinite


class AssetTransferRoutingScenario(RoutingContract):
    """Inputs needed to convert an aggregate rebalancing plan into routes."""

    scenario_id: str = Field(min_length=1)
    planning_start_date: date
    equipment_category: str = Field(min_length=1)
    planning_period_hours: PositiveFinite = 24.0
    aggregate_plan: GeographicRebalancingPlan
    initial_inventory_by_zone: dict[str, StrictInt]
    zones: list[TransferRoutingZone]
    lanes: list[TransferRoutingLane]
    assets: list[TransferRoutingAsset]
    vehicles: list[VehicleInput]
    depot: LocationInput
    average_vehicle_speed_kmh: PositiveFinite = 25.0
    asset_release_buffer_min: NonNegativeFinite = 0.0
    time_limit_seconds: PositiveFinite = 30.0
    data_provenance: Literal["synthetic", "observed", "mixed"]
    data_provenance_note: str = Field(min_length=1)
    # Role -> SHA-256 digest; source paths and original filenames are not stored.
    input_source_hashes: dict[str, str] = Field(default_factory=dict)
    travel_matrix: dict[str, dict[str, TransferTravelArc]] | None = None

    @model_validator(mode="after")
    def validate_scenario(self):
        if abs(float(self.planning_period_hours) - 24.0) > 1e-9:
            raise ValueError("asset-level routing currently requires 24-hour planning periods")
        if self.aggregate_plan.status not in {"optimal", "feasible_limit"}:
            raise ValueError("aggregate_plan must contain a feasible optimal/feasible_limit solution")
        if not self.initial_inventory_by_zone:
            raise ValueError("initial_inventory_by_zone must be explicit")
        if any(value < 0 for value in self.initial_inventory_by_zone.values()):
            raise ValueError("initial inventory cannot be negative")
        if not self.zones or not self.vehicles:
            raise ValueError("at least one zone and one vehicle are required")
        zone_ids = [row.zone_id for row in self.zones]
        lane_ids = [row.lane_id for row in self.lanes]
        asset_ids = [row.asset_id for row in self.assets]
        if len(zone_ids) != len(set(zone_ids)):
            raise ValueError("zone IDs must be unique")
        if len(lane_ids) != len(set(lane_ids)):
            raise ValueError("lane IDs must be unique")
        if len(asset_ids) != len(set(asset_ids)):
            raise ValueError("physical asset IDs must be unique; provide one row per physical unit")
        if set(zone_ids) != set(self.initial_inventory_by_zone):
            raise ValueError("zone coordinates and initial inventory must define exactly the same zones")
        zone_set = set(zone_ids)
        lane_map = {row.lane_id: row for row in self.lanes}
        for lane in self.lanes:
            if lane.origin_zone_id not in zone_set or lane.destination_zone_id not in zone_set:
                raise ValueError(f"lane {lane.lane_id!r} references an unknown zone")
        for asset in self.assets:
            if asset.equipment_category != self.equipment_category:
                raise ValueError("all physical assets must match the single equipment_category")
            if asset.current_zone_id not in zone_set:
                raise ValueError(f"asset {asset.asset_id!r} references an unknown current zone")
        observed_inventory = {zone: 0 for zone in zone_ids}
        for asset in self.assets:
            observed_inventory[asset.current_zone_id] += 1
        normalized_inventory = {zone: int(self.initial_inventory_by_zone[zone]) for zone in zone_ids}
        if observed_inventory != normalized_inventory:
            raise ValueError(
                "physical asset registry must reconcile exactly to aggregate plan initial inventory; "
                f"registry={observed_inventory}, plan={normalized_inventory}"
            )
        if not self.assets:
            raise ValueError("at least one physical asset record is required")
        for role, digest in self.input_source_hashes.items():
            if not role.strip() or len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
                raise ValueError("input_source_hashes must map non-empty roles to lowercase SHA-256 hex digests")
        # The existing route-column solver supports a homogeneous fleet only.
        for vehicle in self.vehicles:
            if vehicle.supported_equipment_categories is not None and self.equipment_category not in vehicle.supported_equipment_categories:
                raise ValueError(
                    f"vehicle {vehicle.vehicle_id!r} is not compatible with scenario equipment_category {self.equipment_category!r}"
                )
            if vehicle.max_payload_weight_kg is not None or vehicle.max_payload_volume_m3 is not None:
                raise ValueError(
                    "the 0.13 transfer-routing adapter has no per-asset weight/volume fields; "
                    "use the 0.16 integrated-operations input contract for payload-dimension limits"
                )
        vehicle_signatures = {
            (
                float(v.capacity_units), float(v.shift_start_min), float(v.shift_end_min),
                float(v.fixed_activation_cost_toman), float(v.cost_per_km_toman),
                float(v.driver_cost_per_hour_toman),
                tuple(v.supported_equipment_categories or ()),
                v.max_payload_weight_kg, v.max_payload_volume_m3,
            ) for v in self.vehicles
        }
        vehicle_ids = [vehicle.vehicle_id for vehicle in self.vehicles]
        if len(vehicle_ids) != len(set(vehicle_ids)):
            raise ValueError("vehicle IDs must be unique")
        if len(vehicle_signatures) != 1:
            raise ValueError("MEPO 0.13 currently requires a homogeneous vehicle fleet")
        if any(float(v.shift_end_min) <= float(v.shift_start_min) for v in self.vehicles):
            raise ValueError("vehicle shift must have positive duration")
        # Every aggregate plan decision must resolve to the exact directed lane.
        plan_units_by_lane_period: dict[tuple[str, int], int] = {}
        for decision in self.aggregate_plan.transfer_decisions:
            lane = lane_map.get(decision.lane_id)
            if lane is None:
                raise ValueError(f"aggregate plan references missing lane {decision.lane_id!r}")
            if lane.origin_zone_id != decision.origin_zone_id or lane.destination_zone_id != decision.destination_zone_id:
                raise ValueError(f"lane {decision.lane_id!r} endpoints do not match aggregate plan")
            if decision.units > lane.max_units_per_period:
                raise ValueError(f"aggregate plan exceeds route-lane capacity for {decision.lane_id!r}")
            key = (decision.lane_id, int(decision.departure_period))
            plan_units_by_lane_period[key] = plan_units_by_lane_period.get(key, 0) + int(decision.units)
        for (lane_id, period), units in plan_units_by_lane_period.items():
            if units > lane_map[lane_id].max_units_per_period:
                raise ValueError(f"aggregate plan exceeds lane {lane_id!r} capacity in period {period}")
        if self.travel_matrix is not None:
            known_locations = zone_set | {self.depot.location_id}
            matrix_pairs = set()
            for origin, destinations in self.travel_matrix.items():
                if origin not in known_locations:
                    raise ValueError(f"travel matrix has unknown origin {origin!r}")
                for destination in destinations:
                    if destination not in known_locations or origin == destination:
                        raise ValueError(f"travel matrix has invalid destination {destination!r}")
                    matrix_pairs.add((origin, destination))
            for origin in known_locations:
                for destination in known_locations:
                    if origin != destination and (origin, destination) not in matrix_pairs:
                        raise ValueError(f"travel matrix missing directed arc {origin!r}->{destination!r}")
        return self


class AssetTransferRoutingPlan(RoutingContract):
    status: Literal["optimal", "feasible_limit", "partial", "infeasible", "no_transfers"]
    message: str
    scenario_id: str
    equipment_category: str
    planning_start_date: date
    planned_asset_moves: StrictInt = Field(ge=0)
    routed_asset_moves: StrictInt = Field(ge=0)
    unassigned_asset_moves: StrictInt = Field(ge=0)
    aggregate_lane_transfer_cost_toman: NonNegativeFinite
    vehicle_route_cost_toman: NonNegativeFinite
    asset_assignments: list[dict[str, Any]]
    unrouted_decisions: list[dict[str, Any]]
    period_routes: list[dict[str, Any]]
    scheduled_transfers: list[dict[str, Any]]
    # Exact ScheduledAssetTransfer contract rows for EventSimulationConfig.
    simulation_schedule: list[dict[str, Any]]
    run_metadata: dict[str, Any]

    @model_validator(mode="after")
    def reconcile(self):
        if self.routed_asset_moves + self.unassigned_asset_moves != self.planned_asset_moves:
            raise ValueError("routed plus unassigned asset moves must equal planned asset moves")
        if len(self.scheduled_transfers) != self.routed_asset_moves:
            raise ValueError("scheduled_transfers must contain one record per routed physical asset")
        if len(self.simulation_schedule) != self.routed_asset_moves:
            raise ValueError("simulation_schedule must contain one row per routed physical asset")
        expected_fields = {
            "transfer_id", "asset_id", "lane_id", "asset_lock_time_hours",
            "departure_time_hours", "planned_arrival_time_hours",
        }
        for row in self.simulation_schedule:
            if set(row) != expected_fields:
                raise ValueError("simulation_schedule rows must match the exact ScheduledAssetTransfer contract")
            if float(row["asset_lock_time_hours"]) > float(row["departure_time_hours"]):
                raise ValueError("simulation_schedule asset lock cannot be later than vehicle departure")
            if float(row["departure_time_hours"]) >= float(row["planned_arrival_time_hours"]):
                raise ValueError("simulation_schedule arrival must be later than vehicle departure")
        return self


def _route_lane_capacity_reason() -> str:
    return (
        "no feasible eligible physical asset at the origin: check asset inventory, owner transfer authorization, "
        "availability window and vehicle load"
    )


def plan_asset_level_transfers(
    scenario: AssetTransferRoutingScenario | dict[str, Any],
) -> AssetTransferRoutingPlan:
    """Map aggregate moves to unique assets and route them period by period.

    Each period is solved as one same-day routing batch. Aggregate moves that
    cannot be fully mapped to eligible assets or routed by the supplied fleet
    remain explicitly unrouted; they are never silently substituted.
    """
    model = scenario if isinstance(scenario, AssetTransferRoutingScenario) else AssetTransferRoutingScenario.model_validate(scenario)
    zones = {row.zone_id: row.model_dump() for row in model.zones}
    lanes = {row.lane_id: row for row in model.lanes}
    assets = {row.asset_id: row.model_copy(deep=True) for row in model.assets}
    vehicles = [row.model_dump() for row in model.vehicles]
    vehicle = model.vehicles[0]
    shift_start = float(vehicle.shift_start_min)
    shift_end = float(vehicle.shift_end_min)
    depot = model.depot.model_dump()
    plan_rows = sorted(
        model.aggregate_plan.transfer_decisions,
        key=lambda row: (int(row.departure_period), row.lane_id, row.destination_zone_id),
    )
    planned_moves = sum(int(row.units) for row in plan_rows)
    if planned_moves == 0:
        return AssetTransferRoutingPlan(
            status="no_transfers", message="Aggregate rebalancing plan contains no transfer decisions",
            scenario_id=model.scenario_id, equipment_category=model.equipment_category,
            planning_start_date=model.planning_start_date,
            planned_asset_moves=0, routed_asset_moves=0, unassigned_asset_moves=0,
            aggregate_lane_transfer_cost_toman=0.0, vehicle_route_cost_toman=0.0,
            asset_assignments=[], unrouted_decisions=[], period_routes=[], scheduled_transfers=[],
            simulation_schedule=[], run_metadata=build_run_metadata(
                model_name="asset_level_transfer_vehicle_routing", optimality_scope="trivial_no_transfers",
                assumptions=["aggregate plan contains no moves"], limitations=["no vehicle route was required"],
                input_payload=model.model_dump(mode="json"), config_payload={"period_hours": 24},
                termination_status="optimal", solver_name="not_run",
            ),
        )

    assignments: list[dict[str, Any]] = []
    unrouted: list[dict[str, Any]] = []
    period_results: list[dict[str, Any]] = []
    scheduled: list[dict[str, Any]] = []
    vehicle_cost_total = 0.0
    lane_cost_total = 0.0
    routed_count = 0
    overall_statuses: list[str] = []
    asset_zone = {asset_id: asset.current_zone_id for asset_id, asset in assets.items()}
    asset_available_from = {asset_id: float(asset.available_from_min) for asset_id, asset in assets.items()}
    transfer_id_map: dict[tuple[str, int], str] = {}

    decisions_by_period: dict[int, list[Any]] = {}
    for decision in plan_rows:
        decisions_by_period.setdefault(int(decision.departure_period), []).append(decision)

    for period in sorted(decisions_by_period):
        period_start_min = (period - 1) * 24.0 * 60.0
        period_tasks: list[dict[str, Any]] = []
        period_assignment_rows: list[dict[str, Any]] = []
        period_transfer_meta: dict[str, dict[str, Any]] = {}
        reserved_asset_ids: set[str] = set()
        failed_decisions: list[dict[str, Any]] = []

        for decision in decisions_by_period[period]:
            lane = lanes[decision.lane_id]
            transfer_id = f"MOVE-{decision.lane_id}-P{period}"
            key = (decision.lane_id, period)
            if key in transfer_id_map:
                raise ValueError(f"duplicate aggregate lane-period decision {key}")
            transfer_id_map[key] = transfer_id
            candidates: list[tuple[float, float, str]] = []
            for asset_id, asset in assets.items():
                if asset_zone[asset_id] != lane.origin_zone_id or asset_id in reserved_asset_ids:
                    continue
                if asset.equipment_category != model.equipment_category:
                    continue
                if asset.channel == "third_party_listing" and not asset.transfer_authorized:
                    continue
                if float(asset.vehicle_load_units) > max(float(v.capacity_units) for v in model.vehicles) + 1e-9:
                    continue
                availability_start = max(shift_start, asset_available_from[asset_id] - period_start_min)
                availability_end = shift_end
                if asset.available_until_min is not None:
                    availability_end = min(availability_end, float(asset.available_until_min) - period_start_min)
                latest_pickup_start = availability_end - float(lane.pickup_service_min)
                if availability_start > latest_pickup_start + 1e-9:
                    continue
                candidates.append((availability_start, float(asset.vehicle_load_units), asset_id))
            candidates.sort(key=lambda row: (row[0], row[1], row[2]))
            chosen = candidates[: int(decision.units)]
            if len(chosen) != int(decision.units):
                failed = {
                    "transfer_id": transfer_id, "lane_id": decision.lane_id,
                    "origin_zone_id": decision.origin_zone_id,
                    "destination_zone_id": decision.destination_zone_id,
                    "departure_period": period, "planned_units": int(decision.units),
                    "assigned_units": 0, "missing_units": int(decision.units),
                    "reason": _route_lane_capacity_reason(),
                }
                unrouted.append(failed)
                failed_decisions.append(failed)
                period_assignment_rows.append(failed)
                overall_statuses.append("partial")
                continue

            selected_assets = [row[2] for row in chosen]
            reserved_asset_ids.update(selected_assets)
            period_transfer_meta[transfer_id] = {
                "decision": decision, "lane": lane, "asset_ids": selected_assets,
            }
            for availability_start, _, asset_id in chosen:
                asset = assets[asset_id]
                pickup_latest = shift_end - float(lane.pickup_service_min)
                if asset.available_until_min is not None:
                    pickup_latest = min(
                        pickup_latest,
                        float(asset.available_until_min) - period_start_min - float(lane.pickup_service_min),
                    )
                pair_id = f"{transfer_id}:{asset_id}"
                pickup_task_id = f"{pair_id}:PICKUP"
                delivery_task_id = f"{pair_id}:DELIVERY"
                origin = zones[lane.origin_zone_id]
                destination = zones[lane.destination_zone_id]
                common = {
                    "pair_id": pair_id, "asset_id": asset_id, "transfer_id": transfer_id,
                    "load_units": float(asset.vehicle_load_units),
                }
                period_tasks.append({
                    "task_id": pickup_task_id, "task_type": "supplier_pickup",
                    "location_id": lane.origin_zone_id,
                    "x_km": float(origin["x_km"]), "y_km": float(origin["y_km"]),
                    "service_min": float(lane.pickup_service_min),
                    "earliest_min": float(availability_start), "latest_min": float(pickup_latest),
                    "load_delta": float(asset.vehicle_load_units),
                    "pair_role": "pickup", **common,
                })
                period_tasks.append({
                    "task_id": delivery_task_id, "task_type": "supplier_return",
                    "location_id": lane.destination_zone_id,
                    "x_km": float(destination["x_km"]), "y_km": float(destination["y_km"]),
                    "service_min": float(lane.delivery_service_min),
                    "earliest_min": shift_start,
                    "latest_min": shift_end - float(lane.delivery_service_min),
                    "load_delta": -float(asset.vehicle_load_units),
                    "pair_role": "delivery",
                    "min_elapsed_after_pair_pickup_min": float(lane.travel_time_hours) * 60.0,
                    **common,
                })
                period_assignment_rows.append({
                    "transfer_id": transfer_id, "lane_id": decision.lane_id,
                    "asset_id": asset_id, "origin_zone_id": lane.origin_zone_id,
                    "destination_zone_id": lane.destination_zone_id,
                    "departure_period": period, "assignment_status": "assigned_for_routing",
                    "channel": asset.channel, "owner_id": asset.owner_id,
                })

        assignments.extend(period_assignment_rows)
        if not period_tasks:
            period_results.append({
                "departure_period": period, "status": "no_eligible_assets",
                "message": "No complete transfer decision could be mapped to eligible physical assets",
                "route_count": 0, "asset_moves_routed": 0,
            })
            continue
        if len(period_tasks) > 18:
            for transfer_id, meta in period_transfer_meta.items():
                decision = meta["decision"]
                row = {
                    "transfer_id": transfer_id, "lane_id": decision.lane_id,
                    "departure_period": period, "planned_units": int(decision.units),
                    "assigned_units": 0, "missing_units": int(decision.units),
                    "reason": "daily batch exceeds exact route solver scope of 18 tasks / 9 physical transfers",
                }
                unrouted.append(row)
                overall_statuses.append("partial")
            for row in period_assignment_rows:
                if row.get("assignment_status") == "assigned_for_routing":
                    row["assignment_status"] = "not_routed_batch_limit"
            # Nothing moves when the daily route batch exceeds the exact solver scope.
            period_results.append({
                "departure_period": period, "status": "unsupported_batch_size",
                "message": "more than nine physical moves in one daily batch",
                "route_count": 0, "asset_moves_routed": 0,
            })
            continue

        route_result = solve_vrptw(
            period_tasks, vehicles, depot,
            {"logistics": {"average_vehicle_speed_kmh": float(model.average_vehicle_speed_kmh)}},
            time_limit_seconds=float(model.time_limit_seconds),
            travel_matrix=(
                {origin: {destination: arc.model_dump() for destination, arc in destinations.items()}
                 for origin, destinations in model.travel_matrix.items()}
                if model.travel_matrix is not None else None
            ),
        )
        served_task_ids = [stop["task_id"] for route in route_result.routes for stop in route["stops"]]
        all_tasks_served = sorted(served_task_ids) == sorted(task["task_id"] for task in period_tasks)
        period_route_cost = float(route_result.objective_toman or 0.0) if all_tasks_served else 0.0
        if route_result.status not in {"optimal", "feasible_limit"} or not all_tasks_served:
            for transfer_id, meta in period_transfer_meta.items():
                decision = meta["decision"]
                row = {
                    "transfer_id": transfer_id, "lane_id": decision.lane_id,
                    "departure_period": period, "planned_units": int(decision.units),
                    "assigned_units": 0, "missing_units": int(decision.units),
                    "reason": f"vehicle routing failed: {route_result.status}: {route_result.message}",
                }
                unrouted.append(row)
                overall_statuses.append("partial")
            for row in period_assignment_rows:
                if row.get("assignment_status") == "assigned_for_routing":
                    row["assignment_status"] = "routing_failed"
            period_results.append({
                "departure_period": period, "status": route_result.status,
                "message": route_result.message, "route_count": 0,
                "asset_moves_routed": 0, "solver_gap": route_result.solver_gap,
                "route_diagnostics": route_result.diagnostics,
            })
            continue

        vehicle_cost_total += period_route_cost
        # Attribute the aggregate lane cost only to moves that were actually
        # routed. Vehicle routing costs remain separate to avoid double count.
        lane_period_cost = 0.0
        for transfer_id, meta in period_transfer_meta.items():
            decision = meta["decision"]
            lane_period_cost += float(decision.total_transfer_cost_toman)
        lane_cost_total += lane_period_cost

        stop_lookup = {
            stop["task_id"]: (route["vehicle_id"], stop)
            for route in route_result.routes for stop in route["stops"]
        }
        for transfer_id, meta in period_transfer_meta.items():
            decision = meta["decision"]
            lane = meta["lane"]
            for asset_id in meta["asset_ids"]:
                pair_id = f"{transfer_id}:{asset_id}"
                pickup_vehicle, pickup_stop = stop_lookup[f"{pair_id}:PICKUP"]
                delivery_vehicle, delivery_stop = stop_lookup[f"{pair_id}:DELIVERY"]
                if pickup_vehicle != delivery_vehicle:
                    raise RuntimeError("paired transfer pickup and delivery were assigned to different vehicles")
                if float(delivery_stop["service_start_min"]) + 1e-7 < (
                    float(pickup_stop["service_start_min"]) + float(lane.pickup_service_min)
                    + float(lane.travel_time_hours) * 60.0
                ):
                    raise RuntimeError("routed asset transfer violates the lane's minimum travel time")
                asset_lock_abs_min = period_start_min + float(pickup_stop["service_start_min"])
                departure_abs_min = asset_lock_abs_min + float(lane.pickup_service_min)
                arrival_abs_min = (
                    period_start_min + float(delivery_stop["service_start_min"])
                    + float(lane.delivery_service_min)
                )
                departure_hours = departure_abs_min / 60.0
                arrival_hours = arrival_abs_min / 60.0
                if arrival_hours <= departure_hours:
                    raise RuntimeError("routed transfer arrival must be later than departure")
                scheduled.append({
                    "transfer_id": f"{transfer_id}:{asset_id}", "asset_id": asset_id,
                    "lane_id": lane.lane_id,
                    "asset_lock_time_hours": round(asset_lock_abs_min / 60.0, 6),
                    "departure_time_hours": round(departure_hours, 6),
                    "planned_arrival_time_hours": round(arrival_hours, 6),
                    "departure_period": period, "vehicle_id": pickup_vehicle,
                    "origin_zone_id": lane.origin_zone_id,
                    "destination_zone_id": lane.destination_zone_id,
                    "pickup_service_start_min": round(float(pickup_stop["service_start_min"]), 4),
                    "delivery_service_start_min": round(float(delivery_stop["service_start_min"]), 4),
                    "travel_lower_bound_hours": float(lane.travel_time_hours),
                })
                asset_zone[asset_id] = lane.destination_zone_id
                asset_available_from[asset_id] = arrival_abs_min + float(model.asset_release_buffer_min)
                for row in period_assignment_rows:
                    if row.get("asset_id") == asset_id and row.get("transfer_id") == transfer_id:
                        row["assignment_status"] = "routed"
                        row["vehicle_id"] = pickup_vehicle
                        row["planned_arrival_time_hours"] = round(arrival_hours, 6)
                routed_count += 1

        period_has_missing_decisions = bool(failed_decisions)
        period_results.append({
            "departure_period": period,
            "status": "partial" if period_has_missing_decisions else route_result.status,
            "message": (
                "Routed the eligible subset; one or more aggregate decisions lacked eligible physical assets"
                if period_has_missing_decisions else route_result.message
            ),
            "unassigned_decisions": len(failed_decisions),
            "route_count": len(route_result.routes),
            "asset_moves_routed": sum(len(meta["asset_ids"]) for meta in period_transfer_meta.values()),
            "vehicle_route_cost_toman": period_route_cost,
            "solver_gap": route_result.solver_gap,
            "route_travel_source": (route_result.diagnostics or {}).get("route_travel_source"),
            "routes": route_result.routes,
            "route_run_metadata": route_result.run_metadata,
        })
        overall_statuses.append(route_result.status)

    unassigned_count = planned_moves - routed_count
    if unassigned_count == 0:
        status = "optimal" if all(x == "optimal" for x in overall_statuses) else "feasible_limit"
        message = "All aggregate transfer units were mapped to physical assets and routed"
    elif routed_count > 0:
        status = "partial"
        message = "Some aggregate transfer units were routed; remaining units are explicitly unrouted"
    else:
        status = "infeasible"
        message = (
            "No aggregate transfer units were routed under deterministic asset selection and current route constraints; "
            "this is not a proof that every alternative eligible asset subset is infeasible"
        )

    scheduled.sort(key=lambda row: (
        row["asset_lock_time_hours"], row["departure_time_hours"], row["asset_id"]
    ))
    # This projection intentionally contains only ScheduledAssetTransfer
    # fields, so it can be copied into EventSimulationConfig without dropping
    # or rejecting route-report metadata.
    simulation_schedule = [
        {
            "transfer_id": row["transfer_id"],
            "asset_id": row["asset_id"],
            "lane_id": row["lane_id"],
            "asset_lock_time_hours": row["asset_lock_time_hours"],
            "departure_time_hours": row["departure_time_hours"],
            "planned_arrival_time_hours": row["planned_arrival_time_hours"],
        }
        for row in scheduled
    ]

    # Do not combine lane and vehicle costs: lane cost may already include
    # contracted transportation economics and could overlap vehicle cost.
    metadata = build_run_metadata(
        model_name="asset_level_transfer_vehicle_routing",
        optimality_scope="daily homogeneous-fleet VRPTW over DP-generated route columns; aggregate transfer decisions fixed",
        assumptions=[
            "one equipment category and 24-hour planning periods",
            "aggregate zone-period transfer decisions are fixed, not re-optimized by the routing layer",
            "physical assets are unique and selected only when owner transfer authorization and availability are explicit",
            "asset selection is deterministic greedy by earliest availability, then lower vehicle load, then asset ID",
            "asset-subset selection has no combinatorial backtracking; route infeasibility is scoped to the selected subset",
            "vehicle routes are solved separately by departure period",
            "lane travel time is enforced as a minimum elapsed time from pickup completion to delivery start",
            "the event simulator reserves the asset at pickup-service start, departs after loading and releases it after destination unloading",
            "static directed road matrix used when provided; otherwise Euclidean distance/average speed is an approximation",
        ],
        limitations=[
            "homogeneous vehicles only; one daily batch supports at most nine physical asset moves (18 tasks)",
            "asset selection is greedy rather than jointly optimized with vehicle routing; an infeasible selected subset does not prove all eligible subsets are infeasible",
            "no time-dependent traffic, driver breaks, reloads, multi-trip vehicle scheduling or stochastic travel",
            "aggregate rebalancing and vehicle routing are sequential, not a single integrated MILP",
            "vehicle route cost and aggregate lane transfer cost are reported separately because they may overlap",
            "a routed plan is analytical and not a production dispatch instruction",
        ],
        input_payload=model.model_dump(mode="json"),
        config_payload={"average_vehicle_speed_kmh": float(model.average_vehicle_speed_kmh)},
        termination_status=status,
        solver_name="SciPy milp / HiGHS route-column selection",
    )
    return AssetTransferRoutingPlan(
        status=status, message=message, scenario_id=model.scenario_id,
        equipment_category=model.equipment_category, planning_start_date=model.planning_start_date,
        planned_asset_moves=planned_moves, routed_asset_moves=routed_count,
        unassigned_asset_moves=unassigned_count,
        aggregate_lane_transfer_cost_toman=lane_cost_total,
        vehicle_route_cost_toman=vehicle_cost_total,
        asset_assignments=assignments, unrouted_decisions=unrouted,
        period_routes=period_results, scheduled_transfers=scheduled,
        simulation_schedule=simulation_schedule, run_metadata=metadata,
    )
