from __future__ import annotations

from datetime import datetime, timezone

import pytest

from mepo.economics.reliability import estimate_asset_reliability

UTC = timezone.utc


def ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _asset(asset_id="A-1", **overrides):
    payload = {
        "asset_id": asset_id,
        "equipment_category": "oxygen_concentrator",
        "model_name": "OXY-MODEL-A",
        "channel": "owned_listing",
        "owner_id": "PLATFORM",
        "location_id": "ZONE-A",
        "acquired_at": ts("2026-01-01T00:00:00Z"),
        "purchase_cost_toman": 1_000_000,
        "useful_life_months": 60,
        "residual_value_toman": 100_000,
        "vehicle_load_units": 1,
        "technical_status": "verified_operational",
    }
    payload.update(overrides)
    return payload


def _event(event_id, kind, start, end=None, status="completed", asset_id="A-1"):
    payload = {
        "service_event_id": event_id,
        "asset_id": asset_id,
        "service_type": kind,
        "unavailable_from": ts(start),
        "available_again_at": ts(end) if end else None,
        "status": status,
        "cost_event_id": None,
        "issue_category": "motor" if kind == "repair" else None,
        "note": None,
    }
    return payload


def _estimate(assets, events, **overrides):
    params = {
        "observation_start": ts("2026-01-01T00:00:00Z"),
        "observation_end_exclusive": ts("2026-01-11T00:00:00Z"),
        "observation_timezone": "UTC",
        "confidence_level": 0.95,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic unit-test fixture",
        "source_hashes": {"asset_registry": "a" * 64, "asset_service_events": "b" * 64},
    }
    params.update(overrides)
    return estimate_asset_reliability(assets, events, **params)


def test_reliability_estimator_unions_overlapping_service_downtime_and_censors_ongoing_repair():
    assets = [_asset()]
    events = [
        _event("R-1", "repair", "2026-01-02T00:00:00Z", "2026-01-02T08:00:00Z"),
        _event("PM-1", "preventive_maintenance", "2026-01-02T04:00:00Z", "2026-01-02T12:00:00Z"),
        _event("R-2", "repair", "2026-01-10T00:00:00Z", status="ongoing"),
        _event("C-1", "repair", "2026-01-05T00:00:00Z", status="cancelled"),
    ]
    result = _estimate(assets, events)
    item = result.asset_estimates[0]
    assert item.exposure_hours == pytest.approx(240.0)
    # Union(00:00-12:00) + ongoing 24h repair = 36h, not 44h.
    assert item.total_service_downtime_hours == pytest.approx(36.0)
    assert item.operating_exposure_hours == pytest.approx(204.0)
    assert item.repair_failure_count == 2
    assert item.completed_repair_count == 1
    assert item.ongoing_repair_count == 1
    assert item.cancelled_service_event_count == 1
    assert item.mean_time_between_failures_hours == pytest.approx(102.0)
    assert item.mean_time_to_repair_hours == pytest.approx(8.0)
    assert item.operational_availability_fraction == pytest.approx(0.85)
    assert 0 < item.failure_rate_ci_lower_per_1000_hours < item.failure_rate_per_1000_operating_hours
    assert item.failure_rate_ci_upper_per_1000_hours > item.failure_rate_per_1000_operating_hours
    assert result.report.repair_event_count == 2
    assert result.report.completed_repair_event_count == 1


def test_no_observed_failure_does_not_return_infinite_mtbf_and_keeps_upper_rate_bound():
    result = _estimate([_asset()], [_event("PM-1", "preventive_maintenance", "2026-01-02T00:00:00Z", "2026-01-02T02:00:00Z")])
    item = result.asset_estimates[0]
    assert item.repair_failure_count == 0
    assert item.mean_time_between_failures_hours is None
    assert item.mtbf_ci_lower_hours is not None
    assert item.mtbf_ci_upper_hours is None
    assert item.failure_rate_per_1000_operating_hours == 0
    assert item.failure_rate_ci_lower_per_1000_hours == 0
    assert item.failure_rate_ci_upper_per_1000_hours > 0
    assert item.mean_time_to_repair_hours is None
    assert item.warnings


def test_reliability_estimator_pools_assets_by_category_model_and_channel():
    assets = [
        _asset("A-1"),
        _asset("A-2", acquired_at=ts("2026-01-03T00:00:00Z")),
        _asset("A-3", channel="third_party_listing", owner_id="OWNER-1", acquired_at=None,
               first_listed_at=ts("2026-01-01T00:00:00Z")),
    ]
    events = [
        _event("R-1", "repair", "2026-01-02T00:00:00Z", "2026-01-02T04:00:00Z", asset_id="A-1"),
    ]
    result = _estimate(assets, events)
    assert len(result.asset_estimates) == 3
    assert len(result.group_estimates) == 2
    owned = next(x for x in result.group_estimates if x.channel == "owned_listing")
    assert owned.asset_count == 2
    assert owned.repair_failure_count == 1
    assert owned.completed_repair_count == 1
    assert owned.operating_exposure_hours == pytest.approx(428.0)
    third_party = next(x for x in result.group_estimates if x.channel == "third_party_listing")
    assert third_party.repair_failure_count == 0
    assert third_party.mean_time_between_failures_hours is None


def test_reliability_requires_known_exposure_start_and_timezone_aware_boundaries():
    with pytest.raises(ValueError, match="neither applicable exposure-start"):
        _estimate([_asset(acquired_at=None, first_listed_at=None)], [])
    with pytest.raises(ValueError, match="timezone-aware"):
        _estimate([_asset()], [], observation_start=datetime(2026, 1, 1))


def test_reliability_rejects_unknown_assets_and_duplicate_event_ids():
    with pytest.raises(ValueError, match="unknown asset IDs"):
        _estimate([_asset()], [_event("R-1", "repair", "2026-01-02T00:00:00Z", "2026-01-02T01:00:00Z", asset_id="MISSING")])
    duplicate = _event("R-1", "repair", "2026-01-02T00:00:00Z", "2026-01-02T01:00:00Z")
    with pytest.raises(ValueError, match="duplicate service_event_id"):
        _estimate([_asset()], [duplicate, duplicate])


def test_event_beginning_before_exposure_counts_downtime_but_not_a_new_failure():
    asset = _asset(acquired_at=ts("2026-01-03T00:00:00Z"))
    events = [_event("R-PRE", "repair", "2026-01-02T00:00:00Z", "2026-01-04T00:00:00Z")]
    item = _estimate([asset], events).asset_estimates[0]
    assert item.exposure_hours == pytest.approx(192.0)
    assert item.total_service_downtime_hours == pytest.approx(24.0)
    assert item.repair_failure_count == 0


def test_reliability_estimator_is_deterministic_and_records_source_hashes():
    payload = _estimate([_asset()], [_event("R-1", "repair", "2026-01-02T00:00:00Z", "2026-01-02T02:00:00Z")])
    again = _estimate([_asset()], [_event("R-1", "repair", "2026-01-02T00:00:00Z", "2026-01-02T02:00:00Z")])
    assert payload.model_dump(mode="json") == again.model_dump(mode="json")
    assert payload.report.run_metadata["model_name"] == "asset_reliability_estimation"
    assert payload.report.source_hashes["asset_registry"] == "a" * 64


def test_reliability_output_matches_published_json_schema():
    import json
    from pathlib import Path
    from jsonschema import validate

    output = _estimate(
        [_asset()],
        [_event("R-1", "repair", "2026-01-02T00:00:00Z", "2026-01-02T02:00:00Z")],
    )
    schema_path = Path("schemas/economics/asset_reliability_output.schema.json")
    if schema_path.exists():
        validate(output.model_dump(mode="json"), json.loads(schema_path.read_text(encoding="utf-8")))
