"""Assemble canonical 0.7 JSON from the prepared sourcing CSV templates."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def _rows(path: Path, required: set[str]) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: missing CSV header")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"{path}: duplicate CSV column names are not allowed")
        missing = required - set(reader.fieldnames)
        if missing:
            raise ValueError(f"{path}: missing columns {sorted(missing)}")
        return list(reader)


def _text(row: dict[str, str], key: str, where: str) -> str:
    value = (row.get(key) or "").strip()
    if not value:
        raise ValueError(f"{where}: {key} must not be blank")
    return value


def _int(row: dict[str, str], key: str, where: str) -> int:
    value = _text(row, key, where)
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{where}: {key} must be an integer") from exc


def _meta_float(metadata: dict[str, Any], key: str, *, default: float | None = None) -> float:
    raw = metadata.get(key, default)
    if raw is None:
        raise ValueError(f"scenario metadata: {key} must not be blank")
    if isinstance(raw, bool):
        raise ValueError(f"scenario metadata: {key} must be numeric, not Boolean")
    try:
        return float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"scenario metadata: {key} must be numeric") from exc


def _meta_int(metadata: dict[str, Any], key: str) -> int:
    raw = metadata.get(key)
    if isinstance(raw, bool):
        raise ValueError(f"scenario metadata: {key} must be an integer, not Boolean")
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"scenario metadata: {key} must be an integer") from exc
    if str(value) != str(raw).strip():
        raise ValueError(f"scenario metadata: {key} must be an integer")
    return value


def _float(row: dict[str, str], key: str, where: str, *, default: float | None = None) -> float:
    value = (row.get(key) or "").strip()
    if not value and default is not None:
        return default
    if not value:
        raise ValueError(f"{where}: {key} must not be blank")
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{where}: {key} must be numeric") from exc


def assemble(
    metadata_path: Path,
    segments_path: Path,
    maintenance_path: Path,
    states_path: Path,
    capacity_path: Path,
    demand_path: Path,
) -> dict[str, Any]:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    horizon = _meta_int(metadata, "horizon_days")

    segment_fields = {
        "segment_id", "equipment_category", "location_id", "initial_owned_units",
        "max_new_purchase_units", "acquisition_cost_per_unit_toman", "purchase_lead_days",
        "useful_life_days", "terminal_residual_value_per_new_unit_toman",
        "fixed_owned_cost_per_unit_per_day_toman", "commission_rate",
    }
    segment_rows = _rows(segments_path, segment_fields)
    maintenance_rows = _rows(maintenance_path, {"segment_id", "day_index", "maintenance_unavailable_owned_units"})
    state_rows = _rows(states_path, {"state_id", "probability"})
    capacity_rows = _rows(capacity_path, {"state_id", "segment_id", "day_index", "available_units"})
    demand_fields = {
        "state_id", "cohort_id", "segment_id", "channel", "demand_units", "start_day",
        "return_day_exclusive", "asset_release_day_exclusive", "rental_amount_per_unit_toman",
        "delivery_fee_collected_per_unit_toman", "logistics_cost_per_unit_toman",
        "platform_service_cost_per_unit_toman", "expected_risk_cost_per_unit_toman",
        "minimum_fulfilment_rate",
    }
    demand_rows = _rows(demand_path, demand_fields)

    segments: list[dict[str, Any]] = []
    segment_ids: set[str] = set()
    maintenance_map: dict[str, dict[int, int]] = {}
    for row in maintenance_rows:
        where = f"maintenance row for {row.get('segment_id')}"
        sid, day = _text(row, "segment_id", where), _int(row, "day_index", where)
        if day in maintenance_map.setdefault(sid, {}):
            raise ValueError(f"duplicate maintenance row: {sid}, day {day}")
        maintenance_map[sid][day] = _int(row, "maintenance_unavailable_owned_units", where)

    for index, row in enumerate(segment_rows, start=2):
        where = f"{segments_path.name}:{index}"
        sid = _text(row, "segment_id", where)
        if sid in segment_ids:
            raise ValueError(f"duplicate segment_id: {sid}")
        segment_ids.add(sid)
        daily = maintenance_map.get(sid, {})
        if set(daily) != set(range(1, horizon + 1)):
            raise ValueError(f"{sid}: maintenance rows must cover every day 1..{horizon}")
        segments.append({
            "segment_id": sid,
            "equipment_category": _text(row, "equipment_category", where),
            "location_id": _text(row, "location_id", where),
            "initial_owned_units": _int(row, "initial_owned_units", where),
            "max_new_purchase_units": _int(row, "max_new_purchase_units", where),
            "acquisition_cost_per_unit_toman": _float(row, "acquisition_cost_per_unit_toman", where),
            "purchase_lead_days": _int(row, "purchase_lead_days", where),
            "useful_life_days": _int(row, "useful_life_days", where),
            "terminal_residual_value_per_new_unit_toman": _float(row, "terminal_residual_value_per_new_unit_toman", where),
            "fixed_owned_cost_per_unit_per_day_toman": _float(row, "fixed_owned_cost_per_unit_per_day_toman", where),
            "maintenance_unavailable_owned_units_by_day": [daily[day] for day in range(1, horizon + 1)],
            "commission_rate": _float(row, "commission_rate", where),
        })
    if set(maintenance_map) - segment_ids:
        raise ValueError(f"maintenance rows contain unknown segments: {sorted(set(maintenance_map) - segment_ids)}")
    unknown_capacity_segments = {r.get("segment_id", "").strip() for r in capacity_rows} - segment_ids
    if unknown_capacity_segments:
        raise ValueError(f"capacity rows contain unknown segments: {sorted(unknown_capacity_segments)}")

    states: list[dict[str, Any]] = []
    state_ids: set[str] = set()
    state_context: list[str] = []
    for index, row in enumerate(state_rows, start=2):
        where = f"{states_path.name}:{index}"
        state_id = _text(row, "state_id", where)
        if state_id in state_ids:
            raise ValueError(f"duplicate state_id: {state_id}")
        state_ids.add(state_id)
        state_capacity: list[dict[str, Any]] = []
        for sid in sorted(segment_ids):
            day_map: dict[int, int] = {}
            for cap in capacity_rows:
                if cap.get("state_id", "").strip() == state_id and cap.get("segment_id", "").strip() == sid:
                    day = _int(cap, "day_index", f"capacity {state_id}/{sid}")
                    if day in day_map:
                        raise ValueError(f"duplicate third-party capacity row: {state_id}/{sid}/day {day}")
                    day_map[day] = _int(cap, "available_units", f"capacity {state_id}/{sid}/day {day}")
            if set(day_map) != set(range(1, horizon + 1)):
                raise ValueError(f"{state_id}/{sid}: third-party capacity must cover every day 1..{horizon}")
            state_capacity.append({"segment_id": sid, "available_units_by_day": [day_map[d] for d in range(1, horizon + 1)]})
        cohorts: list[dict[str, Any]] = []
        for index_d, drow in enumerate(demand_rows, start=2):
            if drow.get("state_id", "").strip() != state_id:
                continue
            where_d = f"{demand_path.name}:{index_d}"
            cohorts.append({
                "cohort_id": _text(drow, "cohort_id", where_d),
                "segment_id": _text(drow, "segment_id", where_d),
                "channel": _text(drow, "channel", where_d),
                "demand_units": _int(drow, "demand_units", where_d),
                "start_day": _int(drow, "start_day", where_d),
                "return_day_exclusive": _int(drow, "return_day_exclusive", where_d),
                "asset_release_day_exclusive": _int(drow, "asset_release_day_exclusive", where_d),
                "rental_amount_per_unit_toman": _float(drow, "rental_amount_per_unit_toman", where_d),
                "delivery_fee_collected_per_unit_toman": _float(drow, "delivery_fee_collected_per_unit_toman", where_d),
                "logistics_cost_per_unit_toman": _float(drow, "logistics_cost_per_unit_toman", where_d),
                "platform_service_cost_per_unit_toman": _float(drow, "platform_service_cost_per_unit_toman", where_d),
                "expected_risk_cost_per_unit_toman": _float(drow, "expected_risk_cost_per_unit_toman", where_d),
                "minimum_fulfilment_rate": _float(drow, "minimum_fulfilment_rate", where_d, default=0.0),
            })
        state_probability = _float(row, "probability", where)
        state_payload = {
            "state_id": state_id,
            "probability": state_probability,
            "third_party_capacity": state_capacity,
            "demand_cohorts": cohorts,
        }
        lower_raw = (row.get("probability_lower_bound") or "").strip()
        upper_raw = (row.get("probability_upper_bound") or "").strip()
        if bool(lower_raw) != bool(upper_raw):
            raise ValueError(f"{where}: probability lower and upper bounds must be supplied together")
        if lower_raw:
            state_payload["probability_lower_bound"] = _float(row, "probability_lower_bound", where)
            state_payload["probability_upper_bound"] = _float(row, "probability_upper_bound", where)
        states.append(state_payload)
        # Preserve state construction provenance in the run-level provenance note.
        description = (row.get("state_description") or "").strip()
        method = (row.get("scenario_generation_method") or "").strip()
        window = ", ".join(
            f"{key}={(row.get(key) or '').strip()}" for key in ("source_window_start", "source_window_end")
            if (row.get(key) or "").strip()
        )
        versions = ", ".join(
            f"{key}={(row.get(key) or '').strip()}" for key in (
                "demand_estimator_version", "choice_estimator_version", "supplier_estimator_version"
            ) if (row.get(key) or "").strip()
        )
        state_context.append(
            f"{state_id}: description={description or 'not supplied'}; method={method or 'not supplied'}; "
            f"source_window={window or 'not supplied'}; {versions}"
        )

    unknown_capacity_states = {r.get("state_id", "").strip() for r in capacity_rows} - state_ids
    if unknown_capacity_states:
        raise ValueError(f"capacity rows contain unknown states: {sorted(unknown_capacity_states)}")
    unknown_demand_states = {r.get("state_id", "").strip() for r in demand_rows} - state_ids
    if unknown_demand_states:
        raise ValueError(f"demand rows contain unknown states: {sorted(unknown_demand_states)}")

    provenance_note = _text(metadata, "data_provenance_note", "scenario metadata")
    probability_rule = (metadata.get("scenario_probability_rule") or "").strip()
    if probability_rule:
        provenance_note += f" Scenario probability rule: {probability_rule}."
    if state_context:
        provenance_note += " State provenance: " + " | ".join(state_context)

    return {
        "scenario_id": _text(metadata, "scenario_id", "scenario metadata"),
        "currency": metadata.get("currency", "TOMAN"),
        "horizon_days": horizon,
        "annual_discount_rate": _meta_float(metadata, "annual_discount_rate"),
        "capital_budget_toman": _meta_float(metadata, "capital_budget_toman"),
        "payment_processor_fee_rate": _meta_float(metadata, "payment_processor_fee_rate"),
        "delivery_fee_treatment": metadata.get("delivery_fee_treatment", "gross_principal"),
        "data_provenance": _text(metadata, "data_provenance", "scenario metadata"),
        "data_provenance_note": provenance_note,
        "risk_aversion_weight": _meta_float(metadata, "risk_aversion_weight", default=0.0),
        "shortfall_target_npv_toman": _meta_float(metadata, "shortfall_target_npv_toman", default=0.0),
        "cvar_confidence_level": _meta_float(metadata, "cvar_confidence_level", default=0.95),
        "minimum_system_fulfilment_rate": (
            None if metadata.get("minimum_system_fulfilment_rate") is None
            else _meta_float(metadata, "minimum_system_fulfilment_rate")
        ),
        "chance_constraint_epsilon": (
            None if metadata.get("chance_constraint_epsilon") is None
            else _meta_float(metadata, "chance_constraint_epsilon")
        ),
        "segments": segments,
        "uncertainty_states": states,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--segments", type=Path, required=True)
    parser.add_argument("--maintenance", type=Path, required=True)
    parser.add_argument("--states", type=Path, required=True)
    parser.add_argument("--capacity", type=Path, required=True)
    parser.add_argument("--demand", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    payload = assemble(args.metadata, args.segments, args.maintenance, args.states, args.capacity, args.demand)
    from mepo.economics.stochastic_sourcing import IntegratedSourcingScenario
    validated = IntegratedSourcingScenario.model_validate(payload)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(validated.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Assembled and validated {len(validated.segments)} segments and {len(validated.uncertainty_states)} uncertainty states: {args.output}")


if __name__ == "__main__":
    main()
