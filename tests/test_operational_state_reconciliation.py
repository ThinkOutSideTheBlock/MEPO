from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from mepo.operations.state_reconciliation import (
    OperationalStateSnapshot,
    reconcile_operational_state,
)

AS_OF = "2026-12-22T09:00:00Z"


def base_payload():
    return {
        "snapshot_id": "SNAP-TEST-1",
        "as_of": AS_OF,
        "assets": [
            {
                "asset_id": "A1", "equipment_category": "oxygen_concentrator",
                "supply_channel": "platform_owned", "owner_id": None,
                "zone_id": "Z1", "operational_condition": "serviceable",
                "state_updated_at": "2026-12-22T08:30:00Z",
            },
            {
                "asset_id": "A2", "equipment_category": "wheelchair",
                "supply_channel": "independent_owner", "owner_id": "OWNER-2",
                "zone_id": "Z1", "operational_condition": "failed",
                "state_updated_at": "2026-12-22T08:20:00Z",
            },
        ],
        "listings": [
            {"listing_id": "L1-A", "asset_id": "A1", "is_active": True, "owner_id": None},
            {"listing_id": "L1-B", "asset_id": "A1", "is_active": True, "owner_id": None},
            {"listing_id": "L2", "asset_id": "A2", "is_active": True, "owner_id": "OWNER-2"},
        ],
        "rentals": [],
        "outsourced_repair_cases": [],
    }


def case_payload(asset_id="A2", status="at_contractor"):
    return {
        "service_case_id": "SC-1", "asset_id": asset_id,
        "contractor_id": "CONTRACTOR-1", "status": status,
        "opened_at": "2026-12-21T08:00:00Z",
        "last_updated_at": "2026-12-22T08:00:00Z",
        "accepted_at": "2026-12-21T09:00:00Z",
        "collected_at": "2026-12-21T12:00:00Z",
        "quoted_cost_toman": 1000000,
    }


def result_by_asset(result):
    return {item.asset_id: item for item in result.assets}


def test_multiple_listings_reference_one_physical_asset_without_double_counting():
    result = reconcile_operational_state(base_payload())
    states = result_by_asset(result)
    assert result.asset_count == 2
    assert result.available_asset_count == 1
    assert states["A1"].effective_status == "available"
    assert states["A1"].active_listing_ids == ["L1-A", "L1-B"]
    assert states["A1"].marketplace_exposed is True


def test_failed_asset_is_not_available_without_an_open_service_case():
    result = reconcile_operational_state(base_payload())
    state = result_by_asset(result)["A2"]
    assert state.effective_status == "failed"
    assert state.available_for_new_rental is False


def test_open_outsourced_repair_case_blocks_availability_without_scheduling_contractor():
    payload = base_payload()
    payload["outsourced_repair_cases"] = [case_payload()]
    result = reconcile_operational_state(payload)
    state = result_by_asset(result)["A2"]
    assert state.effective_status == "external_service"
    assert state.available_for_new_rental is False
    assert state.open_service_case_ids == ["SC-1"]
    assert state.contractor_ids == ["CONTRACTOR-1"]


def test_returned_device_remains_blocked_until_release_is_confirmed():
    payload = base_payload()
    case = case_payload(status="returned_pending_release")
    case["returned_at"] = "2026-12-22T08:30:00Z"
    case["last_updated_at"] = "2026-12-22T08:40:00Z"
    payload["outsourced_repair_cases"] = [case]
    result = reconcile_operational_state(payload)
    state = result_by_asset(result)["A2"]
    assert state.effective_status == "awaiting_release"
    assert state.available_for_new_rental is False


def test_released_case_does_not_infer_serviceable_condition():
    payload = base_payload()
    payload["assets"][1]["operational_condition"] = "failed"
    case = case_payload(status="released")
    case["released_at"] = "2026-12-22T08:30:00Z"
    case["last_updated_at"] = "2026-12-22T08:40:00Z"
    payload["outsourced_repair_cases"] = [case]
    result = reconcile_operational_state(payload)
    state = result_by_asset(result)["A2"]
    assert state.effective_status == "failed"
    assert state.available_for_new_rental is False


def test_future_reservation_is_reported_but_does_not_block_current_as_of_state():
    payload = base_payload()
    payload["rentals"] = [{
        "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A1",
        "status": "confirmed", "starts_at": "2026-12-23T09:00:00Z",
        "ends_at": "2026-12-25T09:00:00Z",
    }]
    state = result_by_asset(reconcile_operational_state(payload))["A1"]
    assert state.effective_status == "available"
    assert state.available_for_new_rental is True
    assert state.future_reservation_ids == ["R1"]
    assert state.next_reservation_at == datetime(2026, 12, 23, 9, tzinfo=timezone.utc)


def test_active_rental_is_reported_as_rented():
    payload = base_payload()
    payload["rentals"] = [{
        "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A1",
        "status": "active", "starts_at": "2026-12-22T08:00:00Z",
        "ends_at": "2026-12-24T08:00:00Z",
    }]
    state = result_by_asset(reconcile_operational_state(payload))["A1"]
    assert state.effective_status == "rented"
    assert state.active_rental_ids == ["R1"]
    assert state.available_for_new_rental is False


def test_failed_condition_during_active_rental_is_preserved_as_warning():
    payload = base_payload()
    payload["assets"][0]["operational_condition"] = "failed"
    payload["rentals"] = [{
        "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A1",
        "status": "active", "starts_at": "2026-12-22T08:00:00Z",
        "ends_at": "2026-12-24T08:00:00Z",
    }]
    result = reconcile_operational_state(payload)
    state = result_by_asset(result)["A1"]
    assert state.effective_status == "rented"
    assert "asset_condition_marked_failed_during_rental" in state.blocked_reasons
    assert any(d.code == "active_rental_asset_failed" for d in result.diagnostics)


def test_active_rental_and_outsourced_repair_overlap_is_a_data_conflict():
    payload = base_payload()
    payload["assets"][0]["operational_condition"] = "failed"
    payload["outsourced_repair_cases"] = [case_payload(asset_id="A1")]
    payload["rentals"] = [{
        "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A1",
        "status": "active", "starts_at": "2026-12-22T08:00:00Z",
        "ends_at": "2026-12-24T08:00:00Z",
    }]
    state = result_by_asset(reconcile_operational_state(payload))["A1"]
    assert state.effective_status == "data_conflict"
    assert state.available_for_new_rental is False
    assert "rental_commitment_overlaps_outsourced_repair" in state.blocked_reasons


def test_multiple_active_rentals_for_one_asset_are_a_conflict():
    payload = base_payload()
    rental = {
        "listing_id": "L1-A", "asset_id": "A1", "status": "active",
        "starts_at": "2026-12-22T08:00:00Z", "ends_at": "2026-12-24T08:00:00Z",
    }
    payload["rentals"] = [{"rental_id": "R1", **rental}, {"rental_id": "R2", **rental}]
    state = result_by_asset(reconcile_operational_state(payload))["A1"]
    assert state.effective_status == "data_conflict"
    assert any("multiple_active_rentals" in reason for reason in state.blocked_reasons)


def test_active_rental_outside_as_of_interval_is_a_conflict():
    payload = base_payload()
    payload["rentals"] = [{
        "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A1",
        "status": "active", "starts_at": "2026-12-21T08:00:00Z",
        "ends_at": "2026-12-22T08:00:00Z",
    }]
    result = reconcile_operational_state(payload)
    state = result_by_asset(result)["A1"]
    assert state.effective_status == "data_conflict"
    assert any(d.code == "active_rental_outside_interval" for d in result.diagnostics)


def test_stale_serviceable_asset_becomes_unknown_only_when_threshold_is_supplied():
    payload = base_payload()
    payload["assets"][0]["state_updated_at"] = "2026-12-21T08:00:00Z"
    default_state = result_by_asset(reconcile_operational_state(payload))["A1"]
    threshold_state = result_by_asset(
        reconcile_operational_state(payload, max_asset_state_age_hours=12)
    )["A1"]
    assert default_state.effective_status == "available"
    assert threshold_state.effective_status == "unknown"
    assert threshold_state.available_for_new_rental is False


def test_snapshot_rejects_timezone_naive_timestamps():
    payload = base_payload()
    payload["assets"][0]["state_updated_at"] = "2026-12-22T08:30:00"
    with pytest.raises(ValidationError, match="timezone-aware"):
        OperationalStateSnapshot.model_validate(payload)


def test_snapshot_rejects_future_asset_state_timestamp():
    payload = base_payload()
    payload["assets"][0]["state_updated_at"] = "2026-12-22T10:00:00Z"
    with pytest.raises(ValidationError, match="must not be after snapshot as_of"):
        OperationalStateSnapshot.model_validate(payload)


def test_snapshot_rejects_listing_owner_mismatch():
    payload = base_payload()
    payload["listings"][2]["owner_id"] = "OTHER-OWNER"
    with pytest.raises(ValidationError, match="does not match asset"):
        OperationalStateSnapshot.model_validate(payload)


def test_snapshot_rejects_rental_asset_that_does_not_match_listing():
    payload = base_payload()
    payload["rentals"] = [{
        "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A2",
        "status": "confirmed", "starts_at": "2026-12-23T09:00:00Z",
        "ends_at": "2026-12-25T09:00:00Z",
    }]
    with pytest.raises(ValidationError, match="does not match listing"):
        OperationalStateSnapshot.model_validate(payload)


def test_duplicate_physical_asset_id_is_rejected():
    payload = base_payload()
    payload["assets"].append(dict(payload["assets"][0]))
    with pytest.raises(ValidationError, match="duplicate asset_id"):
        OperationalStateSnapshot.model_validate(payload)


def test_released_case_requires_release_timestamp():
    payload = base_payload()
    payload["outsourced_repair_cases"] = [case_payload(status="released")]
    with pytest.raises(ValidationError, match="require released_at"):
        OperationalStateSnapshot.model_validate(payload)


def test_input_hash_is_reproducible():
    payload = base_payload()
    one = reconcile_operational_state(payload)
    two = reconcile_operational_state(payload)
    assert one.input_hash == two.input_hash


def test_invalid_freshness_threshold_is_rejected():
    with pytest.raises(ValueError, match="finite non-negative"):
        reconcile_operational_state(base_payload(), max_asset_state_age_hours=float("nan"))
    with pytest.raises(ValueError, match="finite non-negative"):
        reconcile_operational_state(base_payload(), max_asset_state_age_hours=-1)


def test_overlapping_future_reservations_are_a_conflict_but_sequential_ones_are_not():
    payload = base_payload()
    payload["rentals"] = [
        {
            "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A1",
            "status": "confirmed", "starts_at": "2026-12-23T09:00:00Z",
            "ends_at": "2026-12-24T09:00:00Z",
        },
        {
            "rental_id": "R2", "listing_id": "L1-B", "asset_id": "A1",
            "status": "confirmed", "starts_at": "2026-12-24T08:00:00Z",
            "ends_at": "2026-12-25T09:00:00Z",
        },
    ]
    state = result_by_asset(reconcile_operational_state(payload))["A1"]
    assert state.effective_status == "data_conflict"
    assert any(reason == "overlapping_rental_commitments_for_one_physical_asset" for reason in state.blocked_reasons)

    payload["rentals"][1]["starts_at"] = "2026-12-24T09:00:00Z"
    sequential_state = result_by_asset(reconcile_operational_state(payload))["A1"]
    assert sequential_state.effective_status == "available"
    assert sequential_state.future_reservation_ids == ["R1", "R2"]


def test_active_and_future_rental_that_overlap_are_a_conflict():
    payload = base_payload()
    payload["rentals"] = [
        {
            "rental_id": "R1", "listing_id": "L1-A", "asset_id": "A1",
            "status": "active", "starts_at": "2026-12-22T08:00:00Z",
            "ends_at": "2026-12-24T08:00:00Z",
        },
        {
            "rental_id": "R2", "listing_id": "L1-B", "asset_id": "A1",
            "status": "confirmed", "starts_at": "2026-12-23T08:00:00Z",
            "ends_at": "2026-12-25T08:00:00Z",
        },
    ]
    state = result_by_asset(reconcile_operational_state(payload))["A1"]
    assert state.effective_status == "data_conflict"
    assert any(reason == "overlapping_rental_commitments_for_one_physical_asset" for reason in state.blocked_reasons)


def test_contractor_id_is_required_after_a_provider_accepts_the_case():
    payload = base_payload()
    case = case_payload()
    case["contractor_id"] = None
    payload["outsourced_repair_cases"] = [case]
    with pytest.raises(ValidationError, match="require contractor_id"):
        OperationalStateSnapshot.model_validate(payload)


def test_service_case_updated_after_snapshot_as_of_is_rejected():
    payload = base_payload()
    case = case_payload()
    case["last_updated_at"] = "2026-12-22T10:00:00Z"
    payload["outsourced_repair_cases"] = [case]
    with pytest.raises(ValidationError, match="must not be after snapshot as_of"):
        OperationalStateSnapshot.model_validate(payload)


def test_published_json_schemas_validate_the_synthetic_snapshot_and_result():
    import json
    from pathlib import Path
    from jsonschema import Draft202012Validator
    from mepo.operations.state_reconciliation import OperationalStateReconciliationResult

    root = Path(__file__).resolve().parents[1]
    input_schema = json.loads((root / "schemas/operational_state_snapshot.schema.json").read_text())
    output_schema = json.loads((root / "schemas/operational_state_reconciliation_result.schema.json").read_text())
    Draft202012Validator.check_schema(input_schema)
    Draft202012Validator.check_schema(output_schema)

    payload = json.loads((root / "data/synthetic/operational_state/snapshot_0_25.json").read_text())
    Draft202012Validator(input_schema).validate(payload)
    result = reconcile_operational_state(payload, max_asset_state_age_hours=24)
    result_payload = result.model_dump(mode="json")
    Draft202012Validator(output_schema).validate(result_payload)
    OperationalStateReconciliationResult.model_validate(result_payload)
