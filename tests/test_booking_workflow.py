from datetime import datetime, timedelta

import pytest

from mepo.core.booking import evaluate_booking_request
from examples.booking_workflow_scenario import (
    advance_booking, begin_booking_flow, mark_logistics_tasks_generated,
    to_confirmed_rental,
)
from mepo.operations.task_generation import generate_daily_tasks


def _get_req(sample_data, request_id):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    req = next(r.copy() for r in requests if r["booking_request_id"] == request_id)
    result = evaluate_booking_request(req, assets, owners, locations, existing, config,
                                      availability_blocks=blocks)
    return config, assets, locations, req, result


def test_owned_instant_booking_confirms_and_generates_tasks(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-001")
    record = begin_booking_flow(req, result, assets[req["selected_asset_id"]], config)
    assert record["state"] == "temporary_hold"
    assert record["selected_asset_id"] == req["selected_asset_id"]
    with pytest.raises(ValueError, match="Only confirmed"):
        to_confirmed_rental(record)

    record = advance_booking(record, "payment_requested", "2027-01-01T08:00:10")
    assert record["state"] == "payment_pending"
    record = advance_booking(record, "payment_authorized", "2027-01-01T08:01:50")
    assert record["state"] == "payment_authorized"
    record = advance_booking(record, "booking_confirmed", "2027-01-01T08:02:00")
    assert record["state"] == "confirmed"
    assert record["history"][:6] == ["requested", "feasibility_passed", "temporary_hold", "payment_pending", "payment_authorized", "confirmed"]
    rental = to_confirmed_rental(record)
    tasks = generate_daily_tasks([rental], assets, locations, "2027-01-09")
    assert len(tasks) == 2
    assert {t["load_delta"] for t in tasks} == {-2.0, 2.0}
    mark_logistics_tasks_generated(record, tasks)
    assert record["logistics_tasks_generated"] is True


def test_third_party_requires_owner_acceptance_before_payment_and_tasks(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-003")
    record = begin_booking_flow(req, result, assets[req["selected_asset_id"]], config)
    assert record["state"] == "temporary_hold"
    with pytest.raises(ValueError, match="Only confirmed"):
        to_confirmed_rental(record)

    record = advance_booking(record, "owner_confirmation_requested", "2027-01-01T08:00:10")
    assert record["state"] == "owner_pending"
    record = advance_booking(record, "owner_accepted", "2027-01-01T08:01:00")
    assert record["state"] == "owner_accepted"
    record = advance_booking(record, "payment_requested", "2027-01-01T08:01:30")
    assert record["state"] == "payment_pending"
    record = advance_booking(record, "payment_authorized", "2027-01-01T08:01:50")
    assert record["state"] == "payment_authorized"
    record = advance_booking(record, "booking_confirmed", "2027-01-01T08:02:00")
    assert record["state"] == "confirmed"
    assert record["history"][:8] == ["requested", "feasibility_passed", "temporary_hold", "owner_pending", "owner_accepted", "payment_pending", "payment_authorized", "confirmed"]
    tasks = generate_daily_tasks([to_confirmed_rental(record)], assets, locations, "2027-01-10")
    assert len(tasks) == 2
    assert all(t["booking_id"] == record["booking_id"] for t in tasks)


def test_payment_failed_releases_hold_and_never_generates_tasks(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-001")
    record = begin_booking_flow(req, result, assets[req["selected_asset_id"]], config)
    record = advance_booking(record, "payment_requested", "2027-01-01T08:00:10")
    record = advance_booking(record, "payment_failed", "2027-01-01T08:02:00")
    assert record["state"] == "payment_failed"
    assert record["terminal"] is True
    assert record["hold_active"] is False
    assert record["logistics_tasks_generated"] is False
    with pytest.raises(ValueError, match="Only confirmed"):
        to_confirmed_rental(record)


def test_owner_rejection_releases_hold(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-003")
    record = begin_booking_flow(req, result, assets[req["selected_asset_id"]], config)
    record = advance_booking(record, "owner_confirmation_requested", "2027-01-01T08:00:10")
    record = advance_booking(record, "owner_rejected", "2027-01-01T08:01:00")
    assert record["state"] == "owner_rejected"
    assert record["hold_active"] is False
    assert record["logistics_tasks_generated"] is False


def test_hold_expiry_is_terminal_and_releases_inventory(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-003")
    record = begin_booking_flow(req, result, assets[req["selected_asset_id"]], config)
    expiry = datetime.fromisoformat(record["hold_expires_at"])
    record = advance_booking(record, "owner_accepted", expiry)
    assert record["state"] == "hold_expired"
    assert record["terminal"] is True
    assert record["hold_active"] is False


def test_pre_start_and_post_rental_buffers_use_half_open_intervals(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    req = next(r.copy() for r in requests if r["booking_request_id"] == "REQ-001")
    # Existing AST-001 booking ends 09:00 plus 3h post-rental preparation.
    req["requested_start"] = "2027-01-08T12:00:00"
    req["requested_end"] = "2027-01-09T12:00:00"
    result = evaluate_booking_request(req, assets, owners, locations, existing, config,
                                      evaluation_time="2027-01-01T08:00:00")
    assert result["feasible"]  # endpoint touch is allowed for half-open intervals

    assets["AST-001"]["pre_start_buffer_hours"] = 1.0
    req["requested_start"] = "2027-01-08T12:30:00"
    req["requested_end"] = "2027-01-09T12:30:00"
    result = evaluate_booking_request(req, assets, owners, locations, existing, config,
                                      evaluation_time="2027-01-01T08:00:00")
    assert not result["feasible"]
    assert any(reason.startswith("asset_calendar_conflict") for reason in result["reasons"])


def test_selected_asset_id_is_immutable_through_workflow(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-001")
    selected_before = req["selected_asset_id"]
    record = begin_booking_flow(req, result, assets[selected_before], config)
    record = advance_booking(record, "payment_requested", "2027-01-01T08:00:10")
    record = advance_booking(record, "payment_authorized", "2027-01-01T08:01:50")
    record = advance_booking(record, "booking_confirmed", "2027-01-01T08:02:00")
    assert req["selected_asset_id"] == selected_before
    assert record["selected_asset_id"] == selected_before


def test_booking_confirmation_requires_prior_payment_authorization(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-001")
    record = begin_booking_flow(req, result, assets[req["selected_asset_id"]], config)
    record = advance_booking(record, "payment_requested", "2027-01-01T08:00:10")
    with pytest.raises(ValueError, match="only valid after payment authorization"):
        advance_booking(record, "booking_confirmed", "2027-01-01T08:01:00")
    assert record["state"] == "payment_pending"


def test_cancellation_releases_temporary_hold_and_generates_no_tasks(sample_data):
    config, assets, locations, req, result = _get_req(sample_data, "REQ-001")
    record = begin_booking_flow(req, result, assets[req["selected_asset_id"]], config)
    record = advance_booking(record, "cancelled", "2027-01-01T08:00:20")
    assert record["state"] == "cancelled"
    assert record["terminal"] is True
    assert record["hold_active"] is False
    assert record["logistics_tasks_generated"] is False
