"""Strict CSV/JSON assembly for analyst-prepared MEPO 0.20 simulation inputs."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from mepo.simulation.contracts import (
    AssetReliabilityPolicy, EventSimulationConfig, ScheduledPreventiveMaintenance,
)

SEGMENT_HEADER = [
    "segment_id", "equipment_category", "service_zone_id", "timezone_name",
    "arrivals_per_day", "booking_lead_time_hours",
    "supplier_response_cutoff_hours", "no_purchase_probability",
    "customer_cancel_probability", "rental_duration_mean_days",
    "rental_duration_cv", "extension_probability", "extension_days_min",
    "extension_days_max", "customer_service_tolerance_hours",
    "hourly_arrival_multipliers_json", "weekday_arrival_multipliers_json",
    "start_weekday_index",
]
CHOICE_HEADER = ["segment_id", "listing_id", "choice_probability"]
LISTING_HEADER = [
    "listing_id", "segment_id", "channel", "owner_id", "capacity_units",
    "physical_asset_ids_json", "rental_duration_km_curve_json", "duration_profile_source_note",
    "rental_amount_per_rental_toman", "delivery_fee_collected_toman",
    "logistics_cost_per_rental_toman", "platform_service_cost_per_rental_toman",
    "expected_risk_cost_per_rental_toman", "commission_rate",
    "delivery_delay_min_hours", "delivery_delay_mode_hours", "delivery_delay_max_hours",
    "cleaning_hours", "maintenance_probability", "maintenance_downtime_min_hours",
    "maintenance_downtime_max_hours",
]
SUPPLIER_HEADER = [
    "owner_id", "shared_capacity_units", "response_probability", "response_latency_min_hours",
    "response_latency_mode_hours", "response_latency_max_hours",
    "acceptance_probability_given_response", "fulfilment_probability_given_acceptance",
    "delivery_delay_min_hours", "delivery_delay_mode_hours", "delivery_delay_max_hours",
]
TRANSFER_LANE_HEADER = [
    "lane_id", "origin_zone_id", "destination_zone_id", "travel_time_hours",
    "cost_per_asset_toman", "max_units_per_day", "cost_bearer",
]
ASSET_INITIAL_LOCATION_HEADER = ["asset_id", "zone_id"]
SCHEDULED_ASSET_TRANSFER_HEADER = [
    "transfer_id", "asset_id", "lane_id", "vehicle_id", "period", "trip_number",
    "asset_lock_time_hours", "departure_time_hours", "planned_arrival_time_hours",
]
LEGACY_SCHEDULED_ASSET_TRANSFER_HEADER = [
    "transfer_id", "asset_id", "lane_id", "asset_lock_time_hours",
    "departure_time_hours", "planned_arrival_time_hours",
]
SCHEDULED_PREVENTIVE_MAINTENANCE_HEADER = [
    "task_id", "asset_id", "action_kind", "team_id", "start_time_hours",
    "end_time_hours", "direct_cost_toman", "post_maintenance_failure_rate_multiplier",
    "cost_bearer", "source_note",
]
ASSET_RELIABILITY_POLICY_HEADER = [
    "asset_id", "channel", "owner_id", "failure_rate_per_1000_operating_hours",
    "repair_response_delay_min_hours", "repair_response_delay_mode_hours",
    "repair_response_delay_max_hours", "repair_duration_min_hours",
    "repair_duration_mode_hours", "repair_duration_max_hours",
    "post_repair_check_hours", "repair_cost_per_failure_toman", "cost_bearer",
    "policy_basis", "source_note",
]


def _read_csv(
    path: Path, expected_header: list[str], *, legacy_headers: list[list[str]] | None = None,
) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        accepted_headers = [expected_header, *(legacy_headers or [])]
        if reader.fieldnames not in accepted_headers:
            raise ValueError(
                f"{path}: CSV header mismatch; expected one of {accepted_headers}, got {reader.fieldnames}"
            )
        rows = []
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"{path}: row {row_number} has extra columns")
            if any(value is None for value in row.values()):
                raise ValueError(f"{path}: row {row_number} has missing columns")
            if all((value or "").strip() == "" for value in row.values()):
                continue
            rows.append({key: (value or "").strip() for key, value in row.items()})
    return rows


def _required(row: dict[str, str], key: str, path: Path, row_number: int) -> str:
    value = row.get(key, "")
    if value == "":
        raise ValueError(f"{path}: row {row_number} field {key!r} is required")
    return value


def _float(row: dict[str, str], key: str, path: Path, row_number: int, *, default: float | None = None) -> float:
    value = row.get(key, "")
    if value == "" and default is not None:
        return default
    try:
        return float(_required(row, key, path, row_number))
    except ValueError as exc:
        raise ValueError(f"{path}: row {row_number} field {key!r} must be a number") from exc


def _int(row: dict[str, str], key: str, path: Path, row_number: int, *, default: int | None = None) -> int:
    value = row.get(key, "")
    if value == "" and default is not None:
        return default
    try:
        parsed = int(_required(row, key, path, row_number))
    except ValueError as exc:
        raise ValueError(f"{path}: row {row_number} field {key!r} must be an integer") from exc
    return parsed


def _json_array(
    row: dict[str, str], key: str, path: Path, row_number: int, *, default: list[Any]
) -> list[Any]:
    value = row.get(key, "")
    if value == "":
        return list(default)
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: row {row_number} field {key!r} must contain a JSON array") from exc
    if not isinstance(parsed, list):
        raise ValueError(f"{path}: row {row_number} field {key!r} must contain a JSON array")
    return parsed


def assemble_simulation_config(
    *,
    metadata_path: str | Path,
    segments_path: str | Path,
    choices_path: str | Path,
    listings_path: str | Path,
    suppliers_path: str | Path,
    transfer_lanes_path: str | Path | None = None,
    asset_initial_locations_path: str | Path | None = None,
    scheduled_transfers_path: str | Path | None = None,
    asset_reliability_policies_path: str | Path | None = None,
    scheduled_preventive_maintenance_path: str | Path | None = None,
) -> EventSimulationConfig:
    """Assemble analyst-facing CSV/JSON inputs into the canonical validated config.

    Geographic transfer files are optional and must be supplied only when a
    scenario explicitly studies asset relocation between service zones.
    """
    metadata_file = Path(metadata_path)
    segment_file = Path(segments_path)
    choice_file = Path(choices_path)
    listing_file = Path(listings_path)
    supplier_file = Path(suppliers_path)
    transfer_lane_file = Path(transfer_lanes_path) if transfer_lanes_path else None
    asset_location_file = Path(asset_initial_locations_path) if asset_initial_locations_path else None
    scheduled_transfer_file = Path(scheduled_transfers_path) if scheduled_transfers_path else None
    reliability_policy_file = Path(asset_reliability_policies_path) if asset_reliability_policies_path else None
    preventive_maintenance_file = Path(scheduled_preventive_maintenance_path) if scheduled_preventive_maintenance_path else None

    if scheduled_transfer_file is not None and transfer_lane_file is None:
        raise ValueError("scheduled_transfers_path requires transfer_lanes_path")

    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("simulation metadata JSON must be an object")

    segment_rows = _read_csv(segment_file, SEGMENT_HEADER)
    choice_rows = _read_csv(choice_file, CHOICE_HEADER)
    listing_rows = _read_csv(listing_file, LISTING_HEADER)
    supplier_rows = _read_csv(supplier_file, SUPPLIER_HEADER)

    choices_by_segment: dict[str, list[dict[str, Any]]] = {}
    for row_number, row in enumerate(choice_rows, start=2):
        segment_id = _required(row, "segment_id", choice_file, row_number)
        choices_by_segment.setdefault(segment_id, []).append({
            "listing_id": _required(row, "listing_id", choice_file, row_number),
            "probability": _float(row, "choice_probability", choice_file, row_number),
        })

    segments = []
    for row_number, row in enumerate(segment_rows, start=2):
        segment_id = _required(row, "segment_id", segment_file, row_number)
        segments.append({
            "segment_id": segment_id,
            "equipment_category": row.get("equipment_category") or None,
            "service_zone_id": row.get("service_zone_id") or None,
            "timezone_name": row.get("timezone_name") or None,
            "arrivals_per_day": _float(row, "arrivals_per_day", segment_file, row_number),
            "booking_lead_time_hours": _float(row, "booking_lead_time_hours", segment_file, row_number),
            "supplier_response_cutoff_hours": _float(row, "supplier_response_cutoff_hours", segment_file, row_number),
            "no_purchase_probability": _float(row, "no_purchase_probability", segment_file, row_number),
            "listing_choices": choices_by_segment.get(segment_id, []),
            "customer_cancel_probability": _float(row, "customer_cancel_probability", segment_file, row_number, default=0.0),
            "rental_duration_mean_days": _float(row, "rental_duration_mean_days", segment_file, row_number),
            "rental_duration_cv": _float(row, "rental_duration_cv", segment_file, row_number, default=0.0),
            "extension_probability": _float(row, "extension_probability", segment_file, row_number, default=0.0),
            "extension_days_min": _int(row, "extension_days_min", segment_file, row_number),
            "extension_days_max": _int(row, "extension_days_max", segment_file, row_number),
            "customer_service_tolerance_hours": _float(row, "customer_service_tolerance_hours", segment_file, row_number, default=2.0),
            "hourly_arrival_multipliers": _json_array(
                row, "hourly_arrival_multipliers_json", segment_file, row_number,
                default=[1.0] * 24,
            ),
            "weekday_arrival_multipliers": _json_array(
                row, "weekday_arrival_multipliers_json", segment_file, row_number,
                default=[1.0] * 7,
            ),
            "start_weekday_index": _int(row, "start_weekday_index", segment_file, row_number, default=0),
        })

    int_listing_fields = {"capacity_units"}
    float_listing_fields = set(LISTING_HEADER) - {
        "listing_id", "segment_id", "channel", "owner_id", "physical_asset_ids_json",
        "rental_duration_km_curve_json", "duration_profile_source_note", *int_listing_fields
    }
    listings = []
    for row_number, row in enumerate(listing_rows, start=2):
        item: dict[str, Any] = {}
        for key in LISTING_HEADER:
            value = row.get(key, "")
            if key == "owner_id":
                item[key] = value or None
            elif key in {"listing_id", "segment_id", "channel"}:
                item[key] = _required(row, key, listing_file, row_number)
            elif key in int_listing_fields:
                item[key] = _int(row, key, listing_file, row_number)
            elif key == "physical_asset_ids_json":
                item["physical_asset_ids"] = _json_array(
                    row, key, listing_file, row_number, default=[]
                )
            elif key == "rental_duration_km_curve_json":
                item["rental_duration_km_curve"] = _json_array(
                    row, key, listing_file, row_number, default=[]
                )
            elif key == "duration_profile_source_note":
                item[key] = value or None
            elif key in float_listing_fields:
                item[key] = _float(row, key, listing_file, row_number)
        listings.append(item)

    suppliers = []
    for row_number, row in enumerate(supplier_rows, start=2):
        item = {"owner_id": _required(row, "owner_id", supplier_file, row_number)}
        shared_capacity = row.get("shared_capacity_units", "")
        item["shared_capacity_units"] = (
            None if shared_capacity == ""
            else _int(row, "shared_capacity_units", supplier_file, row_number)
        )
        for key in SUPPLIER_HEADER[2:]:
            item[key] = _float(row, key, supplier_file, row_number)
        suppliers.append(item)

    transfer_lanes: list[dict[str, Any]] = []
    if transfer_lane_file is not None:
        for row_number, row in enumerate(_read_csv(transfer_lane_file, TRANSFER_LANE_HEADER), start=2):
            transfer_lanes.append({
                "lane_id": _required(row, "lane_id", transfer_lane_file, row_number),
                "origin_zone_id": _required(row, "origin_zone_id", transfer_lane_file, row_number),
                "destination_zone_id": _required(row, "destination_zone_id", transfer_lane_file, row_number),
                "travel_time_hours": _float(row, "travel_time_hours", transfer_lane_file, row_number),
                "cost_per_asset_toman": _float(row, "cost_per_asset_toman", transfer_lane_file, row_number),
                "max_units_per_day": _int(row, "max_units_per_day", transfer_lane_file, row_number),
                "cost_bearer": _required(row, "cost_bearer", transfer_lane_file, row_number),
            })

    asset_initial_locations: list[dict[str, Any]] = []
    if asset_location_file is not None:
        for row_number, row in enumerate(_read_csv(asset_location_file, ASSET_INITIAL_LOCATION_HEADER), start=2):
            asset_initial_locations.append({
                "asset_id": _required(row, "asset_id", asset_location_file, row_number),
                "zone_id": _required(row, "zone_id", asset_location_file, row_number),
            })

    scheduled_transfers: list[dict[str, Any]] = []
    if scheduled_transfer_file is not None:
        for row_number, row in enumerate(_read_csv(
            scheduled_transfer_file, SCHEDULED_ASSET_TRANSFER_HEADER,
            legacy_headers=[LEGACY_SCHEDULED_ASSET_TRANSFER_HEADER],
        ), start=2):
            scheduled_transfers.append({
                "transfer_id": _required(row, "transfer_id", scheduled_transfer_file, row_number),
                "asset_id": _required(row, "asset_id", scheduled_transfer_file, row_number),
                "lane_id": _required(row, "lane_id", scheduled_transfer_file, row_number),
                "vehicle_id": row.get("vehicle_id") or None,
                "period": (_int(row, "period", scheduled_transfer_file, row_number) if row.get("period", "") != "" else None),
                "trip_number": _int(row, "trip_number", scheduled_transfer_file, row_number, default=1),
                "asset_lock_time_hours": (
                    _float(row, "asset_lock_time_hours", scheduled_transfer_file, row_number)
                    if row.get("asset_lock_time_hours", "") != "" else None
                ),
                "departure_time_hours": _float(row, "departure_time_hours", scheduled_transfer_file, row_number),
                "planned_arrival_time_hours": (
                    _float(row, "planned_arrival_time_hours", scheduled_transfer_file, row_number)
                    if row.get("planned_arrival_time_hours", "") != "" else None
                ),
            })

    asset_reliability_policies: list[dict[str, Any]] = []
    if reliability_policy_file is not None:
        if reliability_policy_file.suffix.lower() == ".json":
            raw_policies = json.loads(reliability_policy_file.read_text(encoding="utf-8"))
            if not isinstance(raw_policies, list):
                raise ValueError(f"{reliability_policy_file}: reliability policies JSON must be an array")
            for index, raw_policy in enumerate(raw_policies, start=1):
                if not isinstance(raw_policy, dict):
                    raise ValueError(f"{reliability_policy_file}: item {index} must be an object")
                asset_reliability_policies.append(
                    AssetReliabilityPolicy.model_validate(raw_policy).model_dump(mode="json")
                )
        else:
            for row_number, row in enumerate(
                _read_csv(reliability_policy_file, ASSET_RELIABILITY_POLICY_HEADER), start=2
            ):
                asset_reliability_policies.append({
                    "asset_id": _required(row, "asset_id", reliability_policy_file, row_number),
                    "channel": _required(row, "channel", reliability_policy_file, row_number),
                    "owner_id": row.get("owner_id") or None,
                    "failure_rate_per_1000_operating_hours": _float(
                        row, "failure_rate_per_1000_operating_hours", reliability_policy_file, row_number
                    ),
                    "repair_response_delay_min_hours": _float(
                        row, "repair_response_delay_min_hours", reliability_policy_file, row_number, default=0.0
                    ),
                    "repair_response_delay_mode_hours": _float(
                        row, "repair_response_delay_mode_hours", reliability_policy_file, row_number, default=0.0
                    ),
                    "repair_response_delay_max_hours": _float(
                        row, "repair_response_delay_max_hours", reliability_policy_file, row_number, default=0.0
                    ),
                    "repair_duration_min_hours": _float(
                        row, "repair_duration_min_hours", reliability_policy_file, row_number
                    ),
                    "repair_duration_mode_hours": _float(
                        row, "repair_duration_mode_hours", reliability_policy_file, row_number
                    ),
                    "repair_duration_max_hours": _float(
                        row, "repair_duration_max_hours", reliability_policy_file, row_number
                    ),
                    "post_repair_check_hours": _float(
                        row, "post_repair_check_hours", reliability_policy_file, row_number, default=0.0
                    ),
                    "repair_cost_per_failure_toman": _float(
                        row, "repair_cost_per_failure_toman", reliability_policy_file, row_number
                    ),
                    "cost_bearer": _required(row, "cost_bearer", reliability_policy_file, row_number),
                    "policy_basis": _required(row, "policy_basis", reliability_policy_file, row_number),
                    "source_note": _required(row, "source_note", reliability_policy_file, row_number),
                })

    scheduled_preventive_maintenance: list[dict[str, Any]] = []
    if preventive_maintenance_file is not None:
        if preventive_maintenance_file.suffix.lower() == ".json":
            raw_windows = json.loads(preventive_maintenance_file.read_text(encoding="utf-8"))
            if not isinstance(raw_windows, list):
                raise ValueError(f"{preventive_maintenance_file}: scheduled preventive maintenance JSON must be an array")
            for index, raw_window in enumerate(raw_windows, start=1):
                if not isinstance(raw_window, dict):
                    raise ValueError(f"{preventive_maintenance_file}: item {index} must be an object")
                scheduled_preventive_maintenance.append(
                    ScheduledPreventiveMaintenance.model_validate(raw_window).model_dump(mode="json")
                )
        else:
            for row_number, row in enumerate(
                _read_csv(preventive_maintenance_file, SCHEDULED_PREVENTIVE_MAINTENANCE_HEADER), start=2
            ):
                scheduled_preventive_maintenance.append({
                    "task_id": _required(row, "task_id", preventive_maintenance_file, row_number),
                    "asset_id": _required(row, "asset_id", preventive_maintenance_file, row_number),
                    "action_kind": _required(row, "action_kind", preventive_maintenance_file, row_number),
                    "team_id": _required(row, "team_id", preventive_maintenance_file, row_number),
                    "start_time_hours": _float(row, "start_time_hours", preventive_maintenance_file, row_number),
                    "end_time_hours": _float(row, "end_time_hours", preventive_maintenance_file, row_number),
                    "direct_cost_toman": _float(row, "direct_cost_toman", preventive_maintenance_file, row_number),
                    "post_maintenance_failure_rate_multiplier": _float(row, "post_maintenance_failure_rate_multiplier", preventive_maintenance_file, row_number),
                    "cost_bearer": _required(row, "cost_bearer", preventive_maintenance_file, row_number),
                    "source_note": _required(row, "source_note", preventive_maintenance_file, row_number),
                })

    canonical = {
        **metadata,
        "segments": segments,
        "listings": listings,
        "supplier_policies": suppliers,
        "transfer_lanes": transfer_lanes,
        "asset_initial_locations": asset_initial_locations,
        "scheduled_asset_transfers": scheduled_transfers,
        "asset_reliability_policies": asset_reliability_policies,
        "scheduled_preventive_maintenance": scheduled_preventive_maintenance,
    }
    return EventSimulationConfig.model_validate(canonical)
