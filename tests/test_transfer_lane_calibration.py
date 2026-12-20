from __future__ import annotations

from datetime import datetime
from hashlib import sha256

import pytest
from pydantic import ValidationError

from mepo.estimation.contracts import AssetTransferEventRecord
from mepo.estimation.transfers import estimate_transfer_lanes


def _record(event_id: str, *, category: str | None = "oxygen_concentrator", status: str = "completed", hours: float = 2.0, cost: float | None = 100_000, distance: float | None = 10.0):
    start = datetime.fromisoformat("2026-01-01T08:00:00+03:30")
    end = datetime.fromisoformat(f"2026-01-01T{8 + int(hours):02d}:00:00+03:30") if hours.is_integer() else datetime.fromtimestamp(start.timestamp() + hours * 3600, tz=start.tzinfo)
    payload = {
        "transfer_event_id": event_id,
        "asset_id": f"ASSET-{event_id}",
        "equipment_category": category,
        "origin_location_id": "ZONE-A",
        "destination_location_id": "ZONE-B",
        "status": status,
        "distance_km": distance,
        "actual_cost_toman": cost,
        "cost_record_reference": f"COST-{event_id}" if cost is not None else None,
    }
    if status == "completed":
        payload["actual_departure_at"] = start.isoformat()
        payload["actual_arrival_at"] = end.isoformat()
    elif status == "planned":
        payload["planned_departure_at"] = start.isoformat()
    return AssetTransferEventRecord.model_validate(payload)


def test_transfer_lane_estimator_summarizes_completed_and_status_counts():
    rows = [_record(f"OK-{i}", hours=float(i), cost=float(i * 10_000), distance=float(i * 2)) for i in range(1, 6)]
    rows.extend([
        _record("FAILED-1", status="failed", hours=1.0, cost=25_000, distance=1.0),
        _record("PLANNED-1", status="planned", cost=None, distance=None),
        _record("CANCELLED-1", status="cancelled", cost=None, distance=None),
    ])
    report = estimate_transfer_lanes(
        rows, provenance="synthetic", provenance_note="unit test", input_sha256=sha256(b"fixture").hexdigest()
    )
    assert len(report.estimates) == 1
    estimate = report.estimates[0]
    assert (estimate.completed_events, estimate.failed_events, estimate.planned_events, estimate.cancelled_events) == (5, 1, 1, 1)
    assert estimate.travel_time_sample_size == 5
    assert estimate.mean_travel_time_hours == pytest.approx(3.0)
    assert estimate.median_travel_time_hours == pytest.approx(3.0)
    assert estimate.median_distance_km == pytest.approx(5.0)
    assert estimate.median_actual_cost_toman == pytest.approx(27_500)
    assert estimate.distance_sample_size == 6  # includes recorded distance from the failed attempt
    assert estimate.actual_cost_sample_size == 6  # includes the recorded cost of a failed attempt
    assert report.warnings == []


def test_missing_category_is_kept_separate_as_unknown():
    rows = [
        _record("KNOWN", category="oxygen_concentrator"),
        _record("UNKNOWN", category=None),
    ]
    report = estimate_transfer_lanes(
        rows, provenance="observed", provenance_note="unit test", input_sha256=sha256(b"records").hexdigest()
    )
    assert {row.equipment_category for row in report.estimates} == {"oxygen_concentrator", "unknown"}
    assert any("equipment category missing" in warning for warning in report.warnings)


def test_estimator_refuses_invalid_sha256():
    with pytest.raises(ValueError, match="64-character"):
        estimate_transfer_lanes(
            [_record("OK")], provenance="synthetic", provenance_note="unit test", input_sha256="bad"
        )


def test_completed_records_require_actual_timestamps():
    with pytest.raises(ValidationError, match="requires actual departure and arrival"):
        AssetTransferEventRecord(
            transfer_event_id="TX-MISSING", asset_id="ASSET-X",
            origin_location_id="ZONE-A", destination_location_id="ZONE-B", status="completed",
        )


def test_duplicate_transfer_event_ids_rejected():
    row = _record("DUP")
    with pytest.raises(ValueError, match="must be unique"):
        estimate_transfer_lanes(
            [row, row], provenance="synthetic", provenance_note="unit test",
            input_sha256=sha256(b"duplicate").hexdigest(),
        )


def test_empty_input_is_explicitly_warned():
    report = estimate_transfer_lanes(
        [], provenance="observed", provenance_note="empty source extract",
        input_sha256=sha256(b"").hexdigest(),
    )
    assert report.estimates == []
    assert any("no transfer-event records" in warning for warning in report.warnings)
