"""Strict CSV/JSON assembly for preventive-maintenance planning scenarios."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from mepo.economics.preventive import (
    MaintenanceTeamCapacity, PreventiveMaintenanceScenario, PreventiveMaintenanceTask,
)

TASK_HEADER = [
    "task_id", "asset_id", "equipment_category", "required_skill",
    "earliest_day_index", "latest_day_index", "duration_hours",
    "maintenance_cost_toman", "downtime_opportunity_cost_per_hour_toman",
    "failure_rate_per_1000_operating_hours", "post_maintenance_failure_rate_multiplier",
    "operating_hours_per_day", "expected_corrective_repair_cost_per_failure_toman",
    "expected_corrective_repair_downtime_hours", "mandatory", "deferral_penalty_toman",
    "minimum_expected_availability_fraction", "cost_bearer", "action_kind", "source_note",
]
TEAM_HEADER = ["team_id", "skills_json", "daily_capacity_hours_json", "shift_start_hour"]


def _read_csv(path: Path, expected: list[str]) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != expected:
            raise ValueError(f"{path}: CSV header mismatch; expected {expected}, got {reader.fieldnames}")
        rows: list[dict[str, str]] = []
        for row_number, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path}: row {row_number} has missing or extra columns")
            if all((value or "").strip() == "" for value in row.values()):
                continue
            rows.append({key: (value or "").strip() for key, value in row.items()})
        return rows


def _json_value(text: str, *, path: Path, row_number: int, field: str, expected_type: type):
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: row {row_number} field {field!r} must contain JSON") from exc
    if not isinstance(value, expected_type):
        raise ValueError(f"{path}: row {row_number} field {field!r} has the wrong JSON type")
    return value


def _float(row: dict[str, str], field: str, path: Path, row_number: int, *, optional: bool = False):
    value = row.get(field, "")
    if optional and value == "":
        return None
    if value == "":
        raise ValueError(f"{path}: row {row_number} field {field!r} is required")
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{path}: row {row_number} field {field!r} must be numeric") from exc


def _int(row: dict[str, str], field: str, path: Path, row_number: int) -> int:
    try:
        return int(row[field])
    except (ValueError, KeyError) as exc:
        raise ValueError(f"{path}: row {row_number} field {field!r} must be an integer") from exc


def _bool(row: dict[str, str], field: str, path: Path, row_number: int) -> bool:
    value = row.get(field, "").lower()
    if value in {"true", "1", "yes"}:
        return True
    if value in {"false", "0", "no"}:
        return False
    raise ValueError(f"{path}: row {row_number} field {field!r} must be true/false")


def assemble_preventive_maintenance_scenario(
    *, metadata_path: str | Path, tasks_path: str | Path, teams_path: str | Path,
) -> PreventiveMaintenanceScenario:
    metadata_file, task_file, team_file = Path(metadata_path), Path(tasks_path), Path(teams_path)
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("preventive-maintenance metadata JSON must be an object")

    tasks: list[dict[str, Any]] = []
    for row_number, row in enumerate(_read_csv(task_file, TASK_HEADER), start=2):
        tasks.append({
            "task_id": row["task_id"], "asset_id": row["asset_id"],
            "equipment_category": row["equipment_category"], "required_skill": row["required_skill"],
            "earliest_day_index": _int(row, "earliest_day_index", task_file, row_number),
            "latest_day_index": _int(row, "latest_day_index", task_file, row_number),
            "duration_hours": _float(row, "duration_hours", task_file, row_number),
            "maintenance_cost_toman": _float(row, "maintenance_cost_toman", task_file, row_number),
            "downtime_opportunity_cost_per_hour_toman": _float(row, "downtime_opportunity_cost_per_hour_toman", task_file, row_number),
            "failure_rate_per_1000_operating_hours": _float(row, "failure_rate_per_1000_operating_hours", task_file, row_number),
            "post_maintenance_failure_rate_multiplier": _float(row, "post_maintenance_failure_rate_multiplier", task_file, row_number),
            "operating_hours_per_day": _float(row, "operating_hours_per_day", task_file, row_number),
            "expected_corrective_repair_cost_per_failure_toman": _float(row, "expected_corrective_repair_cost_per_failure_toman", task_file, row_number),
            "expected_corrective_repair_downtime_hours": _float(row, "expected_corrective_repair_downtime_hours", task_file, row_number),
            "mandatory": _bool(row, "mandatory", task_file, row_number),
            "deferral_penalty_toman": _float(row, "deferral_penalty_toman", task_file, row_number),
            "minimum_expected_availability_fraction": _float(row, "minimum_expected_availability_fraction", task_file, row_number, optional=True),
            "cost_bearer": row["cost_bearer"], "action_kind": row["action_kind"], "source_note": row["source_note"],
        })

    teams: list[dict[str, Any]] = []
    for row_number, row in enumerate(_read_csv(team_file, TEAM_HEADER), start=2):
        teams.append({
            "team_id": row["team_id"],
            "skills": _json_value(row["skills_json"], path=team_file, row_number=row_number, field="skills_json", expected_type=list),
            "daily_capacity_hours": _json_value(row["daily_capacity_hours_json"], path=team_file, row_number=row_number, field="daily_capacity_hours_json", expected_type=list),
            "shift_start_hour": _float(row, "shift_start_hour", team_file, row_number),
        })
    payload = {**metadata, "tasks": tasks, "teams": teams}
    return PreventiveMaintenanceScenario.model_validate(payload)
