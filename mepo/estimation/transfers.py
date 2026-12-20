"""Descriptive calibration of geographic transfer lanes from recorded events."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from statistics import mean
from typing import Any, Literal

import numpy as np
from pydantic import Field, StrictInt

from mepo.estimation.contracts import AssetTransferEventRecord, EstimationRecord
from mepo.schemas import NonNegativeFinite, build_run_metadata


class TransferLaneEstimate(EstimationRecord):
    """Observed operational summary for one category and directed OD pair."""

    equipment_category: str
    origin_location_id: str
    destination_location_id: str
    planned_events: StrictInt = Field(ge=0)
    completed_events: StrictInt = Field(ge=0)
    failed_events: StrictInt = Field(ge=0)
    cancelled_events: StrictInt = Field(ge=0)
    travel_time_sample_size: StrictInt = Field(ge=0)
    mean_travel_time_hours: NonNegativeFinite | None = None
    median_travel_time_hours: NonNegativeFinite | None = None
    p90_travel_time_hours: NonNegativeFinite | None = None
    distance_sample_size: StrictInt = Field(ge=0)
    median_distance_km: NonNegativeFinite | None = None
    p90_distance_km: NonNegativeFinite | None = None
    actual_cost_sample_size: StrictInt = Field(ge=0)
    median_actual_cost_toman: NonNegativeFinite | None = None
    p90_actual_cost_toman: NonNegativeFinite | None = None


class TransferLaneCalibrationReport(EstimationRecord):
    model_name: str
    model_version: str = "0.12.0"
    source_record_count: StrictInt = Field(ge=0)
    input_sha256: str
    provenance: Literal["synthetic", "observed", "mixed"]
    provenance_note: str = Field(min_length=1)
    estimates: list[TransferLaneEstimate]
    warnings: list[str] = Field(default_factory=list)
    run_metadata: dict[str, Any]


def _summary(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    array = np.asarray(values, dtype=float)
    return float(np.quantile(array, 0.50)), float(np.quantile(array, 0.90))


def estimate_transfer_lanes(
    records: list[AssetTransferEventRecord],
    *,
    provenance: Literal["synthetic", "observed", "mixed"],
    provenance_note: str,
    input_sha256: str,
) -> TransferLaneCalibrationReport:
    """Summarize completed travel times and observed distance/cost by category × OD.

    This is descriptive only. It never writes a `TransferLane` automatically and
    does not infer a vehicle-routing cost, cost bearer, or future travel-time
    distribution from an unverified small sample.
    """
    if not input_sha256 or len(input_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in input_sha256.lower()):
        raise ValueError("input_sha256 must be a 64-character hexadecimal SHA-256 digest")
    event_ids = [row.transfer_event_id for row in records]
    if len(event_ids) != len(set(event_ids)):
        raise ValueError("transfer_event_id values must be unique before lane calibration")
    grouped: dict[tuple[str, str, str], list[AssetTransferEventRecord]] = {}
    for row in records:
        category = row.equipment_category.strip() if row.equipment_category else "unknown"
        category = category or "unknown"
        grouped.setdefault((category, row.origin_location_id, row.destination_location_id), []).append(row)

    estimates: list[TransferLaneEstimate] = []
    warnings: list[str] = []
    if not records:
        warnings.append("no transfer-event records supplied; no lane summaries produced")
    for (category, origin, destination), rows in sorted(grouped.items()):
        completed = [row for row in rows if row.status == "completed"]
        travel_hours = [
            (row.actual_arrival_at - row.actual_departure_at).total_seconds() / 3600.0
            for row in completed
            if row.actual_arrival_at is not None and row.actual_departure_at is not None
        ]
        distances = [float(row.distance_km) for row in rows if row.distance_km is not None]
        actual_costs = [float(row.actual_cost_toman) for row in rows if row.actual_cost_toman is not None]
        median_time, p90_time = _summary(travel_hours)
        median_distance, p90_distance = _summary(distances)
        median_cost, p90_cost = _summary(actual_costs)
        if category == "unknown":
            warnings.append(f"{origin}->{destination}: equipment category missing; kept in an 'unknown' group")
        if not travel_hours:
            warnings.append(f"{category} {origin}->{destination}: no completed transfer with actual timestamps")
        if len(travel_hours) < 5:
            warnings.append(f"{category} {origin}->{destination}: fewer than five completed travel-time observations")
        if len(actual_costs) < 5:
            warnings.append(f"{category} {origin}->{destination}: fewer than five actual-cost observations")
        estimates.append(TransferLaneEstimate(
            equipment_category=category,
            origin_location_id=origin,
            destination_location_id=destination,
            planned_events=sum(row.status == "planned" for row in rows),
            completed_events=len(completed),
            failed_events=sum(row.status == "failed" for row in rows),
            cancelled_events=sum(row.status == "cancelled" for row in rows),
            travel_time_sample_size=len(travel_hours),
            mean_travel_time_hours=float(mean(travel_hours)) if travel_hours else None,
            median_travel_time_hours=median_time,
            p90_travel_time_hours=p90_time,
            distance_sample_size=len(distances),
            median_distance_km=median_distance,
            p90_distance_km=p90_distance,
            actual_cost_sample_size=len(actual_costs),
            median_actual_cost_toman=median_cost,
            p90_actual_cost_toman=p90_cost,
        ))

    metadata = build_run_metadata(
        model_name="descriptive_transfer_lane_calibration",
        model_version="0.12.0",
        input_contract_version="0.12.0",
        optimality_scope="descriptive_summary_only_no_inferential_or_causal_claim",
        assumptions=[
            "travel-time estimates use completed records with actual timezone-aware departure and arrival timestamps",
            "distance and actual cost summaries use only non-missing values in the source records",
            "records are grouped by equipment category and directed origin-destination pair",
            "missing equipment category is kept in an explicit unknown group and is not pooled with named categories",
        ],
        limitations=[
            "summaries are empirical descriptive quantiles, not confidence intervals or future predictive distributions",
            "no congestion, time-of-day, vehicle, provider, seasonality or route-class adjustment is estimated",
            "actual cost may reflect different payer/contracts and must be reviewed before using as optimizer resource cost",
            "small samples are warned and must not be interpreted as reliable lane calibration",
            "this report does not automatically create or approve simulation/optimizer lane inputs",
        ],
        input_payload={"source_record_count": len(records), "input_sha256": input_sha256},
        config_payload={"provenance": provenance, "provenance_note": provenance_note},
        solver_name="none_descriptive_estimation",
        solver_version="none",
        termination_status="completed",
    )
    return TransferLaneCalibrationReport(
        model_name="descriptive_transfer_lane_calibration",
        source_record_count=len(records),
        input_sha256=input_sha256,
        provenance=provenance,
        provenance_note=provenance_note,
        estimates=estimates,
        warnings=warnings,
        run_metadata=metadata,
    )


def calibrate_transfer_lanes_from_csv(
    input_path: str | Path,
    *,
    provenance: Literal["synthetic", "observed", "mixed"],
    provenance_note: str,
) -> TransferLaneCalibrationReport:
    from mepo.estimation.ingestion import read_validated_csv

    path = Path(input_path)
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    records = read_validated_csv(path, AssetTransferEventRecord)
    return estimate_transfer_lanes(
        records,
        provenance=provenance,
        provenance_note=provenance_note,
        input_sha256=digest,
    )
