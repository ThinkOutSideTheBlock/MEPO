"""Assemble an MEPO 0.13 asset-transfer routing scenario from de-identified files."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from mepo.operations.transfer_routing import AssetTransferRoutingScenario

ASSET_HEADER = [
    "asset_id", "equipment_category", "current_zone_id", "channel", "owner_id",
    "transfer_authorized", "vehicle_load_units", "available_from_min", "available_until_min",
]
ZONE_HEADER = ["zone_id", "x_km", "y_km"]
LANE_HEADER = [
    "lane_id", "origin_zone_id", "destination_zone_id", "travel_time_hours",
    "max_units_per_period", "pickup_service_min", "delivery_service_min",
]
VEHICLE_HEADER = [
    "vehicle_id", "capacity_units", "shift_start_min", "shift_end_min",
    "fixed_activation_cost_toman", "cost_per_km_toman", "driver_cost_per_hour_toman",
]
ROAD_MATRIX_HEADER = ["origin_location_id", "destination_location_id", "distance_km", "travel_min"]
METADATA_KEYS = {
    "scenario_id", "planning_start_date", "equipment_category", "initial_inventory_by_zone",
    "depot", "average_vehicle_speed_kmh", "asset_release_buffer_min", "time_limit_seconds",
    "data_provenance", "data_provenance_note",
}


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_csv(path: Path, header: list[str]) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != header:
            raise ValueError(f"{path}: expected exact CSV header {header}; got {reader.fieldnames}")
        rows = []
        for row_number, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path}: row {row_number} has missing/extra columns")
            values = {key: (value or "").strip() for key, value in row.items()}
            if all(value == "" for value in values.values()):
                continue
            rows.append(values)
        return rows


def _required(row: dict[str, str], key: str, path: Path, row_number: int) -> str:
    value = row.get(key, "")
    if value == "":
        raise ValueError(f"{path}: row {row_number} field {key!r} is required")
    return value


def _float(row: dict[str, str], key: str, path: Path, row_number: int, *, optional: bool = False):
    value = row.get(key, "")
    if value == "" and optional:
        return None
    try:
        return float(_required(row, key, path, row_number))
    except ValueError as exc:
        raise ValueError(f"{path}: row {row_number} field {key!r} must be numeric") from exc


def _int(row: dict[str, str], key: str, path: Path, row_number: int) -> int:
    try:
        return int(_required(row, key, path, row_number))
    except ValueError as exc:
        raise ValueError(f"{path}: row {row_number} field {key!r} must be an integer") from exc


def _bool(row: dict[str, str], key: str, path: Path, row_number: int) -> bool:
    raw = _required(row, key, path, row_number).casefold()
    if raw not in {"true", "false"}:
        raise ValueError(f"{path}: row {row_number} field {key!r} must be true or false")
    return raw == "true"


def assemble(
    metadata_path: Path,
    plan_path: Path,
    assets_path: Path,
    zones_path: Path,
    lanes_path: Path,
    vehicles_path: Path,
    road_matrix_path: Path | None,
) -> AssetTransferRoutingScenario:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    extra = set(metadata) - METADATA_KEYS
    missing = METADATA_KEYS - set(metadata)
    if extra or missing:
        raise ValueError(f"metadata keys mismatch; missing={sorted(missing)}, extra={sorted(extra)}")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    assets = []
    for number, row in enumerate(_read_csv(assets_path, ASSET_HEADER), start=2):
        assets.append({
            "asset_id": _required(row, "asset_id", assets_path, number),
            "equipment_category": _required(row, "equipment_category", assets_path, number),
            "current_zone_id": _required(row, "current_zone_id", assets_path, number),
            "channel": _required(row, "channel", assets_path, number),
            "owner_id": row["owner_id"] or None,
            "transfer_authorized": _bool(row, "transfer_authorized", assets_path, number),
            "vehicle_load_units": _float(row, "vehicle_load_units", assets_path, number),
            "available_from_min": _float(row, "available_from_min", assets_path, number),
            "available_until_min": _float(row, "available_until_min", assets_path, number, optional=True),
        })

    zones = []
    for number, row in enumerate(_read_csv(zones_path, ZONE_HEADER), start=2):
        zones.append({
            "zone_id": _required(row, "zone_id", zones_path, number),
            "x_km": _float(row, "x_km", zones_path, number),
            "y_km": _float(row, "y_km", zones_path, number),
        })

    lanes = []
    for number, row in enumerate(_read_csv(lanes_path, LANE_HEADER), start=2):
        lanes.append({
            "lane_id": _required(row, "lane_id", lanes_path, number),
            "origin_zone_id": _required(row, "origin_zone_id", lanes_path, number),
            "destination_zone_id": _required(row, "destination_zone_id", lanes_path, number),
            "travel_time_hours": _float(row, "travel_time_hours", lanes_path, number),
            "max_units_per_period": _int(row, "max_units_per_period", lanes_path, number),
            "pickup_service_min": _float(row, "pickup_service_min", lanes_path, number),
            "delivery_service_min": _float(row, "delivery_service_min", lanes_path, number),
        })

    vehicles = []
    for number, row in enumerate(_read_csv(vehicles_path, VEHICLE_HEADER), start=2):
        vehicles.append({
            "vehicle_id": _required(row, "vehicle_id", vehicles_path, number),
            "capacity_units": _float(row, "capacity_units", vehicles_path, number),
            "shift_start_min": _float(row, "shift_start_min", vehicles_path, number),
            "shift_end_min": _float(row, "shift_end_min", vehicles_path, number),
            "fixed_activation_cost_toman": _float(row, "fixed_activation_cost_toman", vehicles_path, number),
            "cost_per_km_toman": _float(row, "cost_per_km_toman", vehicles_path, number),
            "driver_cost_per_hour_toman": _float(row, "driver_cost_per_hour_toman", vehicles_path, number),
        })

    matrix: dict[str, dict[str, dict[str, float]]] | None = None
    if road_matrix_path is not None:
        matrix = {}
        seen_arcs = set()
        for number, row in enumerate(_read_csv(road_matrix_path, ROAD_MATRIX_HEADER), start=2):
            origin = _required(row, "origin_location_id", road_matrix_path, number)
            destination = _required(row, "destination_location_id", road_matrix_path, number)
            if (origin, destination) in seen_arcs:
                raise ValueError(f"{road_matrix_path}: duplicate directed arc {origin!r}->{destination!r}")
            seen_arcs.add((origin, destination))
            matrix.setdefault(origin, {})[destination] = {
                "distance_km": _float(row, "distance_km", road_matrix_path, number),
                "travel_min": _float(row, "travel_min", road_matrix_path, number),
            }

    source_paths = {
        "scenario_metadata": metadata_path,
        "aggregate_plan": plan_path,
        "physical_asset_registry": assets_path,
        "zone_coordinates": zones_path,
        "transfer_lanes": lanes_path,
        "vehicle_fleet": vehicles_path,
    }
    if road_matrix_path is not None:
        source_paths["directed_travel_matrix"] = road_matrix_path

    payload: dict[str, Any] = {
        **metadata,
        "aggregate_plan": plan,
        "assets": assets,
        "zones": zones,
        "lanes": lanes,
        "vehicles": vehicles,
        "input_source_hashes": {role: _hash(path) for role, path in source_paths.items()},
    }
    if matrix is not None:
        payload["travel_matrix"] = matrix
    return AssetTransferRoutingScenario.model_validate(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--zones", required=True, type=Path)
    parser.add_argument("--lanes", required=True, type=Path)
    parser.add_argument("--vehicles", required=True, type=Path)
    parser.add_argument("--road-matrix", type=Path, default=None)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    scenario = assemble(
        args.metadata, args.plan, args.assets, args.zones, args.lanes,
        args.vehicles, args.road_matrix,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(
        f"Scenario={scenario.scenario_id}; assets={len(scenario.assets)}; "
        f"lanes={len(scenario.lanes)}; source_hashes={len(scenario.input_source_hashes)}"
    )
    print(f"Wrote validated scenario to {args.output}")


if __name__ == "__main__":
    main()
