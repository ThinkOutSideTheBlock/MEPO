"""Strict CSV/JSON assembler for MEPO 0.17 multi-category multi-trip integrated operations scenarios."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from mepo.operations.integrated import IntegratedOperationsScenario


HEADERS = {
    "assets": [
        "asset_id", "equipment_category", "initial_zone_id", "channel", "owner_id",
        "platform_net_contribution_per_rental_toman", "transfer_authorized", "vehicle_load_units",
        "vehicle_load_weight_kg", "vehicle_load_volume_m3",
        "available_from_min", "available_until_min",
        "purchase_candidate", "available_from_period", "initial_occupied_until_period", "purchase_cost_toman",
    ],
    "zones": ["zone_id", "x_km", "y_km"],
    "lanes": [
        "lane_id", "origin_zone_id", "destination_zone_id", "travel_time_hours",
        "max_units_per_period", "pickup_service_min", "delivery_service_min",
        "non_vehicle_transfer_cost_per_asset_toman",
    ],
    "demand": [
        "equipment_category", "zone_id", "period", "demand_units", "unmet_penalty_per_unit_toman",
        "rental_duration_periods",
    ],
    "fleet": [
        "vehicle_id", "capacity_units", "shift_start_min", "shift_end_min",
        "fixed_activation_cost_toman", "cost_per_km_toman", "driver_cost_per_hour_toman",
        "depot_turnaround_min", "driver_rest_between_trips_min",
        "max_payload_weight_kg", "max_payload_volume_m3", "supported_equipment_categories_json",
    ],
    "travel_matrix": ["origin_location_id", "destination_location_id", "distance_km", "travel_min"],
    "owner_capacity": ["owner_id", "transfer_capacity_per_period"],
    "lifecycle_profiles": [
        "asset_id", "acquisition_cost_toman", "installation_commissioning_cost_toman",
        "useful_life_months", "residual_value_toman", "annual_discount_rate",
        "planned_maintenance_cost_per_month_toman", "expected_repair_cost_per_month_toman",
        "insurance_cost_per_month_toman", "expected_downtime_hours_per_month",
        "downtime_opportunity_cost_per_hour_toman", "end_of_life_disposal_cost_toman",
    ],
}


LEGACY_FLEET_HEADERS = [
    "vehicle_id", "capacity_units", "shift_start_min", "shift_end_min",
    "fixed_activation_cost_toman", "cost_per_km_toman", "driver_cost_per_hour_toman",
    "max_payload_weight_kg", "max_payload_volume_m3", "supported_equipment_categories_json",
]


def _read_csv(path: Path, role: str, *, allow_empty: bool = False) -> tuple[list[dict[str, str]], str]:
    if not path.is_file():
        raise FileNotFoundError(f"missing {role} input CSV: {path.name}")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        accepted_headers = [HEADERS[role]]
        if role == "fleet":
            accepted_headers.append(LEGACY_FLEET_HEADERS)
        if reader.fieldnames not in accepted_headers:
            raise ValueError(f"{role} CSV header mismatch; expected one of={accepted_headers}, observed={reader.fieldnames}")
        rows = list(reader)
    cleaned = []
    for index, row in enumerate(rows, start=2):
        if None in row:
            raise ValueError(f"{role} CSV row {index} contains extra unnamed fields")
        if any(value is None for value in row.values()):
            raise ValueError(f"{role} CSV row {index} has missing cells")
        cleaned.append(row)
    if not cleaned and not allow_empty:
        raise ValueError(f"{role} CSV must contain at least one data row")
    return cleaned, digest


def _float(value: str, field: str, *, nullable: bool = False) -> float | None:
    if value == "" and nullable:
        return None
    if value == "":
        raise ValueError(f"required numeric field {field} is blank")
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"field {field} must be numeric") from exc


def _int(value: str, field: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise ValueError(f"field {field} must be an integer") from exc
    return number


def _bool(value: str, field: str) -> bool:
    normalized = value.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValueError(f"field {field} must be exactly true or false")


def assemble_integrated_scenario(input_dir: str | Path, metadata_path: str | Path) -> IntegratedOperationsScenario:
    root = Path(input_dir)
    metadata_file = Path(metadata_path)
    metadata_raw = metadata_file.read_bytes()
    metadata = json.loads(metadata_raw.decode("utf-8"))
    hashes: dict[str, str] = {"scenario_metadata": hashlib.sha256(metadata_raw).hexdigest()}

    names = {
        "assets": "integrated_assets.csv",
        "zones": "zones.csv",
        "lanes": "lanes.csv",
        "demand": "period_demand.csv",
        "fleet": "vehicle_fleet.csv",
        "travel_matrix": "directed_travel_matrix.csv",
        "owner_capacity": "owner_transfer_capacity.csv",
    }
    rows: dict[str, list[dict[str, str]]] = {}
    for role, filename in names.items():
        rows[role], hashes[role] = _read_csv(root / filename, role, allow_empty=role in {"lanes", "travel_matrix", "owner_capacity"})
    lifecycle_path = root / "asset_lifecycle_profiles.csv"
    if lifecycle_path.exists():
        rows["lifecycle_profiles"], hashes["lifecycle_profiles"] = _read_csv(
            lifecycle_path, "lifecycle_profiles", allow_empty=True
        )
    else:
        rows["lifecycle_profiles"] = []

    assets = []
    for row in rows["assets"]:
        assets.append({
            "asset_id": row["asset_id"], "equipment_category": row["equipment_category"],
            "initial_zone_id": row["initial_zone_id"], "channel": row["channel"],
            "owner_id": row["owner_id"] or None,
            "platform_net_contribution_per_rental_toman": _float(
                row["platform_net_contribution_per_rental_toman"], "platform_net_contribution_per_rental_toman"
            ),
            "transfer_authorized": _bool(row["transfer_authorized"], "transfer_authorized"),
            "vehicle_load_units": _float(row["vehicle_load_units"], "vehicle_load_units"),
            "vehicle_load_weight_kg": _float(row["vehicle_load_weight_kg"], "vehicle_load_weight_kg", nullable=True),
            "vehicle_load_volume_m3": _float(row["vehicle_load_volume_m3"], "vehicle_load_volume_m3", nullable=True),
            "available_from_min": _float(row["available_from_min"], "available_from_min"),
            "available_until_min": _float(row["available_until_min"], "available_until_min", nullable=True),
            "purchase_candidate": _bool(row["purchase_candidate"], "purchase_candidate"),
            "available_from_period": _int(row["available_from_period"], "available_from_period"),
            "initial_occupied_until_period": _int(row["initial_occupied_until_period"], "initial_occupied_until_period"),
            "purchase_cost_toman": _float(row["purchase_cost_toman"], "purchase_cost_toman"),
        })
    zones = [{
        "zone_id": row["zone_id"], "x_km": _float(row["x_km"], "x_km"),
        "y_km": _float(row["y_km"], "y_km"),
    } for row in rows["zones"]]
    lanes = [{
        "lane_id": row["lane_id"], "origin_zone_id": row["origin_zone_id"],
        "destination_zone_id": row["destination_zone_id"],
        "travel_time_hours": _float(row["travel_time_hours"], "travel_time_hours"),
        "max_units_per_period": _int(row["max_units_per_period"], "max_units_per_period"),
        "pickup_service_min": _float(row["pickup_service_min"], "pickup_service_min"),
        "delivery_service_min": _float(row["delivery_service_min"], "delivery_service_min"),
        "non_vehicle_transfer_cost_per_asset_toman": _float(
            row["non_vehicle_transfer_cost_per_asset_toman"], "non_vehicle_transfer_cost_per_asset_toman"
        ),
    } for row in rows["lanes"]]
    demand = [{
        "equipment_category": row["equipment_category"] or None,
        "zone_id": row["zone_id"], "period": _int(row["period"], "period"),
        "demand_units": _int(row["demand_units"], "demand_units"),
        "unmet_penalty_per_unit_toman": _float(row["unmet_penalty_per_unit_toman"], "unmet_penalty_per_unit_toman"),
        "rental_duration_periods": _int(row["rental_duration_periods"], "rental_duration_periods"),
    } for row in rows["demand"]]
    fleet = [{
        "vehicle_id": row["vehicle_id"], "capacity_units": _float(row["capacity_units"], "capacity_units"),
        "shift_start_min": _float(row["shift_start_min"], "shift_start_min"),
        "shift_end_min": _float(row["shift_end_min"], "shift_end_min"),
        "fixed_activation_cost_toman": _float(row["fixed_activation_cost_toman"], "fixed_activation_cost_toman"),
        "cost_per_km_toman": _float(row["cost_per_km_toman"], "cost_per_km_toman"),
        "driver_cost_per_hour_toman": _float(row["driver_cost_per_hour_toman"], "driver_cost_per_hour_toman"),
        # Legacy 0.14-0.16 fleet CSVs remain accepted. Multi-trip users should
        # explicitly populate these two new per-vehicle schedule parameters.
        "depot_turnaround_min": _float(row.get("depot_turnaround_min") or "30", "depot_turnaround_min"),
        "driver_rest_between_trips_min": _float(row.get("driver_rest_between_trips_min") or "0", "driver_rest_between_trips_min"),
        "max_payload_weight_kg": _float(row["max_payload_weight_kg"], "max_payload_weight_kg", nullable=True),
        "max_payload_volume_m3": _float(row["max_payload_volume_m3"], "max_payload_volume_m3", nullable=True),
        "supported_equipment_categories": (
            json.loads(row["supported_equipment_categories_json"])
            if row["supported_equipment_categories_json"] else None
        ),
    } for row in rows["fleet"]]
    lifecycle_profiles = [{
        "asset_id": row["asset_id"],
        "acquisition_cost_toman": _float(row["acquisition_cost_toman"], "acquisition_cost_toman"),
        "installation_commissioning_cost_toman": _float(row["installation_commissioning_cost_toman"], "installation_commissioning_cost_toman"),
        "useful_life_months": _int(row["useful_life_months"], "useful_life_months"),
        "residual_value_toman": _float(row["residual_value_toman"], "residual_value_toman"),
        "annual_discount_rate": _float(row["annual_discount_rate"], "annual_discount_rate"),
        "planned_maintenance_cost_per_month_toman": _float(row["planned_maintenance_cost_per_month_toman"], "planned_maintenance_cost_per_month_toman"),
        "expected_repair_cost_per_month_toman": _float(row["expected_repair_cost_per_month_toman"], "expected_repair_cost_per_month_toman"),
        "insurance_cost_per_month_toman": _float(row["insurance_cost_per_month_toman"], "insurance_cost_per_month_toman"),
        "expected_downtime_hours_per_month": _float(row["expected_downtime_hours_per_month"], "expected_downtime_hours_per_month"),
        "downtime_opportunity_cost_per_hour_toman": _float(row["downtime_opportunity_cost_per_hour_toman"], "downtime_opportunity_cost_per_hour_toman"),
        "end_of_life_disposal_cost_toman": _float(row["end_of_life_disposal_cost_toman"], "end_of_life_disposal_cost_toman"),
    } for row in rows["lifecycle_profiles"]]
    owner_capacity = {
        row["owner_id"]: _int(row["transfer_capacity_per_period"], "transfer_capacity_per_period")
        for row in rows["owner_capacity"]
    }
    if len(owner_capacity) != len(rows["owner_capacity"]):
        raise ValueError("owner_transfer_capacity.csv contains duplicate owner_id rows")

    travel_matrix: dict[str, dict[str, dict[str, float]]] | None = None
    if rows["travel_matrix"]:
        travel_matrix = {}
        seen_arcs: set[tuple[str, str]] = set()
        for row in rows["travel_matrix"]:
            origin, destination = row["origin_location_id"], row["destination_location_id"]
            key = (origin, destination)
            if key in seen_arcs:
                raise ValueError(f"duplicate directed travel arc {origin!r}->{destination!r}")
            seen_arcs.add(key)
            travel_matrix.setdefault(origin, {})[destination] = {
                "distance_km": _float(row["distance_km"], "distance_km"),
                "travel_min": _float(row["travel_min"], "travel_min"),
            }

    initial_inventory = {zone["zone_id"]: 0 for zone in zones}
    initial_inventory_by_category_zone = {
        category: {zone["zone_id"]: 0 for zone in zones}
        for category in metadata.get("equipment_categories", [])
    }
    if not initial_inventory_by_category_zone and metadata.get("equipment_category"):
        initial_inventory_by_category_zone[metadata["equipment_category"]] = {
            zone["zone_id"]: 0 for zone in zones
        }
    for asset in assets:
        if not asset["purchase_candidate"]:
            initial_inventory[asset["initial_zone_id"]] = initial_inventory.get(asset["initial_zone_id"], 0) + 1
            initial_inventory_by_category_zone.setdefault(
                asset["equipment_category"], {zone["zone_id"]: 0 for zone in zones}
            )[asset["initial_zone_id"]] += 1
    payload: dict[str, Any] = {
        **metadata,
        "initial_inventory_by_zone": initial_inventory,
        "initial_inventory_by_category_zone": metadata.get(
            "initial_inventory_by_category_zone", initial_inventory_by_category_zone
        ),
        "assets": assets,
        "zones": zones,
        "lanes": lanes,
        "demand": demand,
        "vehicles": fleet,
        "owner_transfer_capacity_per_period": owner_capacity,
        "input_source_hashes": hashes,
        "travel_matrix": travel_matrix,
        "lifecycle_profiles": lifecycle_profiles,
    }
    return IntegratedOperationsScenario.model_validate(payload)
