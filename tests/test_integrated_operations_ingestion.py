from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from examples.operations.build_toy_integrated_operations import build_scenario
from mepo.operations.integrated_ingestion import HEADERS, assemble_integrated_scenario


def _write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _build_input_dir(root: Path) -> Path:
    scenario = build_scenario().model_dump(mode="json")
    root.mkdir(parents=True, exist_ok=True)
    _write_csv(root / "integrated_assets.csv", HEADERS["assets"], scenario["assets"])
    _write_csv(root / "zones.csv", HEADERS["zones"], scenario["zones"])
    _write_csv(root / "lanes.csv", HEADERS["lanes"], scenario["lanes"])
    _write_csv(root / "period_demand.csv", HEADERS["demand"], scenario["demand"])
    fleet_rows = []
    for row in scenario["vehicles"]:
        fleet_rows.append({
            **{key: row.get(key) for key in HEADERS["fleet"] if key != "supported_equipment_categories_json"},
            "supported_equipment_categories_json": json.dumps(row.get("supported_equipment_categories"), separators=(",", ":"))
            if row.get("supported_equipment_categories") is not None else "",
        })
    _write_csv(root / "vehicle_fleet.csv", HEADERS["fleet"], fleet_rows)
    matrix_rows = [
        {"origin_location_id": origin, "destination_location_id": destination, **arc}
        for origin, destinations in scenario["travel_matrix"].items()
        for destination, arc in destinations.items()
    ]
    _write_csv(root / "directed_travel_matrix.csv", HEADERS["travel_matrix"], matrix_rows)
    _write_csv(root / "owner_transfer_capacity.csv", HEADERS["owner_capacity"], [])
    metadata = {
        key: scenario[key]
        for key in (
            "scenario_id", "equipment_category", "equipment_categories", "horizon_periods", "period_hours",
            "capital_budget_toman", "average_vehicle_speed_kmh", "max_movement_options_per_period",
            "max_moves_per_route", "time_limit_seconds", "mip_rel_gap", "data_provenance",
            "data_provenance_note", "depot", "initial_inventory_by_category_zone",
        )
    }
    metadata_path = root / "scenario_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata_path


def test_integrated_csv_roundtrip_preserves_assets_and_hashes(tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    metadata = _build_input_dir(input_dir)
    scenario = assemble_integrated_scenario(input_dir, metadata)
    assert len(scenario.assets) == 2
    assert scenario.assets[0].initial_occupied_until_period == 1
    assert scenario.assets[0].platform_net_contribution_per_rental_toman == pytest.approx(0.0)
    assert scenario.initial_inventory_by_zone == {"ZONE-A": 1, "ZONE-B": 0}
    assert scenario.travel_matrix is not None
    assert len(scenario.input_source_hashes) == 8
    assert all(len(value) == 64 for value in scenario.input_source_hashes.values())


def test_integrated_csv_assembler_rejects_header_mismatch(tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    metadata = _build_input_dir(input_dir)
    _write_csv(input_dir / "zones.csv", ["zone_id", "x", "y"], [{"zone_id": "A", "x": 1, "y": 2}])
    with pytest.raises(ValueError, match="zones CSV header mismatch"):
        assemble_integrated_scenario(input_dir, metadata)


def test_integrated_csv_assembler_rejects_duplicate_directed_travel_arcs(tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    metadata = _build_input_dir(input_dir)
    with (input_dir / "directed_travel_matrix.csv").open("a", encoding="utf-8") as stream:
        stream.write("DEPOT,ZONE-A,1.0,6.0\n")
    with pytest.raises(ValueError, match="duplicate directed travel arc"):
        assemble_integrated_scenario(input_dir, metadata)


def test_integrated_csv_assembler_rejects_non_boolean_flags(tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    metadata = _build_input_dir(input_dir)
    rows = list(csv.DictReader((input_dir / "integrated_assets.csv").open(encoding="utf-8")))
    rows[0]["transfer_authorized"] = "yes"
    _write_csv(input_dir / "integrated_assets.csv", HEADERS["assets"], rows)
    with pytest.raises(ValueError, match="must be exactly true or false"):
        assemble_integrated_scenario(input_dir, metadata)


def test_integrated_csv_assembler_rejects_missing_platform_net_contribution(tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    metadata = _build_input_dir(input_dir)
    rows = list(csv.DictReader((input_dir / "integrated_assets.csv").open(encoding="utf-8")))
    rows[0]["platform_net_contribution_per_rental_toman"] = ""
    _write_csv(input_dir / "integrated_assets.csv", HEADERS["assets"], rows)
    with pytest.raises(ValueError, match="required numeric field platform_net_contribution_per_rental_toman is blank"):
        assemble_integrated_scenario(input_dir, metadata)


def test_multi_category_csv_roundtrip_preserves_category_inventory_and_fleet_compatibility(tmp_path: Path) -> None:
    from examples.operations.build_toy_multi_category_integrated import build_scenario as build_multi

    scenario = build_multi().model_dump(mode="json")
    input_dir = tmp_path / "multi_inputs"
    input_dir.mkdir(parents=True)
    for role, filename in {
        "assets": "integrated_assets.csv",
        "zones": "zones.csv",
        "lanes": "lanes.csv",
        "demand": "period_demand.csv",
    }.items():
        _write_csv(input_dir / filename, HEADERS[role], scenario[role])

    fleet_rows = []
    for row in scenario["vehicles"]:
        fleet_rows.append({
            **{key: row.get(key) for key in HEADERS["fleet"] if key != "supported_equipment_categories_json"},
            "supported_equipment_categories_json": json.dumps(
                row.get("supported_equipment_categories"), separators=(",", ":")
            ) if row.get("supported_equipment_categories") is not None else "",
        })
    _write_csv(input_dir / "vehicle_fleet.csv", HEADERS["fleet"], fleet_rows)

    matrix_rows = [
        {"origin_location_id": origin, "destination_location_id": destination, **arc}
        for origin, destinations in scenario["travel_matrix"].items()
        for destination, arc in destinations.items()
    ]
    _write_csv(input_dir / "directed_travel_matrix.csv", HEADERS["travel_matrix"], matrix_rows)
    _write_csv(input_dir / "owner_transfer_capacity.csv", HEADERS["owner_capacity"], [])

    metadata = {
        key: scenario[key]
        for key in (
            "scenario_id", "equipment_categories", "initial_inventory_by_category_zone",
            "horizon_periods", "period_hours", "capital_budget_toman",
            "average_vehicle_speed_kmh", "max_movement_options_per_period",
            "max_moves_per_route", "time_limit_seconds", "mip_rel_gap",
            "data_provenance", "data_provenance_note", "depot",
        )
    }
    metadata_path = input_dir / "scenario_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    assembled = assemble_integrated_scenario(input_dir, metadata_path)
    assert assembled.equipment_categories == ["oxygen_concentrator", "wheelchair"]
    assert assembled.initial_inventory_by_category_zone == scenario["initial_inventory_by_category_zone"]
    assert assembled.vehicles[0].supported_equipment_categories == ["oxygen_concentrator", "wheelchair"]
    assert len(assembled.input_source_hashes) == 8


def test_integrated_csv_assembler_accepts_legacy_fleet_header_with_safe_schedule_defaults(tmp_path: Path) -> None:
    from mepo.operations.integrated_ingestion import LEGACY_FLEET_HEADERS

    input_dir = tmp_path / "legacy_inputs"
    metadata = _build_input_dir(input_dir)
    rows = list(csv.DictReader((input_dir / "vehicle_fleet.csv").open(encoding="utf-8")))
    legacy_rows = [{key: row[key] for key in LEGACY_FLEET_HEADERS} for row in rows]
    _write_csv(input_dir / "vehicle_fleet.csv", LEGACY_FLEET_HEADERS, legacy_rows)
    scenario = assemble_integrated_scenario(input_dir, metadata)
    assert scenario.vehicles[0].depot_turnaround_min == pytest.approx(30.0)
    assert scenario.vehicles[0].driver_rest_between_trips_min == pytest.approx(0.0)


def test_integrated_csv_assembler_roundtrips_multitrip_vehicle_schedule_parameters(tmp_path: Path) -> None:
    input_dir = tmp_path / "multitrip_inputs"
    metadata = _build_input_dir(input_dir)
    rows = list(csv.DictReader((input_dir / "vehicle_fleet.csv").open(encoding="utf-8")))
    rows[0]["depot_turnaround_min"] = "45"
    rows[0]["driver_rest_between_trips_min"] = "20"
    _write_csv(input_dir / "vehicle_fleet.csv", HEADERS["fleet"], rows)
    metadata_obj = json.loads(metadata.read_text(encoding="utf-8"))
    metadata_obj["max_trips_per_vehicle_period"] = 2
    metadata_obj["max_trip_schedule_columns_per_vehicle_period"] = 250
    metadata.write_text(json.dumps(metadata_obj), encoding="utf-8")
    scenario = assemble_integrated_scenario(input_dir, metadata)
    assert scenario.vehicles[0].depot_turnaround_min == pytest.approx(45.0)
    assert scenario.vehicles[0].driver_rest_between_trips_min == pytest.approx(20.0)
    assert scenario.max_trips_per_vehicle_period == 2
    assert scenario.max_trip_schedule_columns_per_vehicle_period == 250


def test_integrated_csv_assembler_loads_optional_lifecycle_profiles_and_hashes_file(tmp_path: Path) -> None:
    input_dir = tmp_path / "lifecycle_inputs"
    metadata = _build_input_dir(input_dir)
    scenario = build_scenario()
    profile = {
        "asset_id": "OXY-OWNED-CANDIDATE-001",
        "acquisition_cost_toman": "1400000",
        "installation_commissioning_cost_toman": "100000",
        "useful_life_months": "60",
        "residual_value_toman": "100000",
        "annual_discount_rate": "0.25",
        "planned_maintenance_cost_per_month_toman": "30000",
        "expected_repair_cost_per_month_toman": "15000",
        "insurance_cost_per_month_toman": "5000",
        "expected_downtime_hours_per_month": "6",
        "downtime_opportunity_cost_per_hour_toman": "1000",
        "end_of_life_disposal_cost_toman": "10000",
    }
    _write_csv(input_dir / "asset_lifecycle_profiles.csv", HEADERS["lifecycle_profiles"], [profile])
    assembled = assemble_integrated_scenario(input_dir, metadata)
    assert len(assembled.lifecycle_profiles) == 1
    assert assembled.lifecycle_profiles[0].asset_id == "OXY-OWNED-CANDIDATE-001"
    assert assembled.lifecycle_profiles[0].useful_life_months == 60
    assert "lifecycle_profiles" in assembled.input_source_hashes
    assert len(assembled.input_source_hashes) == 9
