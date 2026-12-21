from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from examples.operations.assemble_asset_transfer_routing import (
    ASSET_HEADER, LANE_HEADER, ROAD_MATRIX_HEADER, VEHICLE_HEADER, ZONE_HEADER,
    assemble,
)
from examples.operations.build_toy_asset_transfer_routing import build_toy_scenario
from mepo.operations.transfer_routing import AssetTransferRoutingScenario


def _write_csv(path: Path, header: list[str], rows: list[dict]):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _make_files(tmp_path: Path):
    scenario = build_toy_scenario()
    metadata = {
        "scenario_id": scenario.scenario_id,
        "planning_start_date": scenario.planning_start_date.isoformat(),
        "equipment_category": scenario.equipment_category,
        "initial_inventory_by_zone": scenario.initial_inventory_by_zone,
        "depot": scenario.depot.model_dump(),
        "average_vehicle_speed_kmh": scenario.average_vehicle_speed_kmh,
        "asset_release_buffer_min": scenario.asset_release_buffer_min,
        "time_limit_seconds": scenario.time_limit_seconds,
        "data_provenance": scenario.data_provenance,
        "data_provenance_note": scenario.data_provenance_note,
    }
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(scenario.aggregate_plan.model_dump_json(indent=2), encoding="utf-8")

    assets_path = tmp_path / "assets.csv"
    _write_csv(assets_path, ASSET_HEADER, [x.model_dump() for x in scenario.assets])
    zones_path = tmp_path / "zones.csv"
    _write_csv(zones_path, ZONE_HEADER, [x.model_dump() for x in scenario.zones])
    lanes_path = tmp_path / "lanes.csv"
    _write_csv(lanes_path, LANE_HEADER, [x.model_dump() for x in scenario.lanes])
    vehicles_path = tmp_path / "vehicles.csv"
    _write_csv(vehicles_path, VEHICLE_HEADER, [{key: x.model_dump().get(key) for key in VEHICLE_HEADER} for x in scenario.vehicles])
    matrix_path = tmp_path / "matrix.csv"
    matrix_rows = []
    for origin, destinations in scenario.travel_matrix.items():
        for destination, arc in destinations.items():
            matrix_rows.append({
                "origin_location_id": origin, "destination_location_id": destination,
                **arc.model_dump(),
            })
    _write_csv(matrix_path, ROAD_MATRIX_HEADER, matrix_rows)
    return metadata_path, plan_path, assets_path, zones_path, lanes_path, vehicles_path, matrix_path


def test_assembler_round_trips_assets_lanes_fleet_road_matrix_and_source_hashes(tmp_path):
    paths = _make_files(tmp_path)
    model = assemble(*paths)
    assert isinstance(model, AssetTransferRoutingScenario)
    assert len(model.assets) == 2
    assert len(model.input_source_hashes) == 7
    assert all(len(value) == 64 for value in model.input_source_hashes.values())
    assert model.travel_matrix is not None
    assert model.travel_matrix["ZONE-A"]["ZONE-B"].travel_min == 60


def test_assembler_rejects_non_boolean_authorization_text(tmp_path):
    paths = list(_make_files(tmp_path))
    assets_path = paths[2]
    rows = list(csv.DictReader(assets_path.open(encoding="utf-8")))
    rows[0]["transfer_authorized"] = "yes"
    _write_csv(assets_path, ASSET_HEADER, rows)
    with pytest.raises(ValueError, match="must be true or false"):
        assemble(*paths)


def test_assembler_rejects_duplicate_directed_road_arcs(tmp_path):
    paths = list(_make_files(tmp_path))
    matrix_path = paths[6]
    rows = list(csv.DictReader(matrix_path.open(encoding="utf-8")))
    rows.append(rows[0])
    _write_csv(matrix_path, ROAD_MATRIX_HEADER, rows)
    with pytest.raises(ValueError, match="duplicate directed arc"):
        assemble(*paths)


def test_assembler_requires_exact_csv_header(tmp_path):
    paths = list(_make_files(tmp_path))
    assets_path = paths[2]
    assets_path.write_text("asset_id,zone_id\nA,ZONE-A\n", encoding="utf-8")
    with pytest.raises(ValueError, match="expected exact CSV header"):
        assemble(*paths)


def test_scenario_rejects_invalid_source_hash_shape(tmp_path):
    payload = build_toy_scenario().model_dump(mode="json")
    payload["input_source_hashes"] = {"assets": "not-a-sha256"}
    with pytest.raises(ValidationError, match="SHA-256"):
        AssetTransferRoutingScenario.model_validate(payload)
