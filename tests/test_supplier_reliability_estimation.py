from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from examples.estimation.generate_synthetic_supplier_data import generate_records
from examples.estimation.run_supplier_reliability_estimator import run_estimator
from mepo.estimation.contracts import SupplierOfferEventRecord
from mepo.estimation.ingestion import CSVValidationError, read_validated_csv, write_records_csv
from mepo.estimation.supplier import estimate_supplier_reliability


T0 = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)


def _event(
    offer_id: str,
    response_status: str,
    *,
    requested_units: int = 1,
    accepted_units: int | None = None,
    fulfillment_status: str = "not_applicable",
    fulfilled_units: int | None = None,
    owner_id: str = "OWN-1",
    category: str = "wheelchair",
    location: str = "ZONE-A",
) -> SupplierOfferEventRecord:
    responded_at = T0 + timedelta(hours=2) if response_status in {"accepted", "partially_accepted", "rejected"} else None
    response_closed_at = None
    if response_status == "no_response_expired":
        response_closed_at = T0 + timedelta(hours=13)
    elif response_status in {"withdrawn_by_platform", "customer_cancelled_before_response"}:
        response_closed_at = T0 + timedelta(hours=1)
    fulfillment_resolved_at = None
    if fulfillment_status not in {"not_applicable", "pending", "unknown"}:
        fulfillment_resolved_at = T0 + timedelta(days=3)
    return SupplierOfferEventRecord(
        offer_id=offer_id,
        request_id=f"REQ-{offer_id}",
        owner_id=owner_id,
        listing_id=f"LST-{owner_id}",
        asset_id=f"AST-{owner_id}",
        channel="third_party_listing",
        contract_id=f"CON-{owner_id}",
        equipment_category=category,
        location_id=location,
        offer_context="customer_selected_listing",
        offered_at=T0,
        response_due_at=T0 + timedelta(hours=12),
        requested_start_at=T0 + timedelta(days=2),
        requested_units=requested_units,
        response_status=response_status,
        responded_at=responded_at,
        response_closed_at=response_closed_at,
        accepted_units=accepted_units,
        fulfillment_status=fulfillment_status,
        fulfillment_resolved_at=fulfillment_resolved_at,
        fulfilled_units=fulfilled_units,
        rental_id=f"RNT-{offer_id}" if fulfillment_status in {"fulfilled", "partially_fulfilled"} else None,
    )


def test_contract_enforces_offer_and_fulfillment_semantics():
    with pytest.raises(ValidationError, match="accepted offer must accept all requested_units"):
        _event("BAD-ACCEPT", "accepted", requested_units=2, accepted_units=1)

    payload = _event("BAD-CHANNEL", "rejected", accepted_units=0).model_dump()
    payload["channel"] = "owned_listing"
    with pytest.raises(ValidationError, match="Input should be 'third_party_listing'"):
        SupplierOfferEventRecord.model_validate(payload)

    with pytest.raises(ValidationError, match="no_response_expired cannot close before response_due_at"):
        SupplierOfferEventRecord(
            offer_id="BAD-TIMEOUT", request_id="R", owner_id="O", listing_id="L", asset_id="A",
            channel="third_party_listing", equipment_category="wheelchair", location_id="Z", offer_context="capacity_probe",
            offered_at=T0, response_due_at=T0 + timedelta(hours=12), requested_start_at=T0 + timedelta(days=2),
            requested_units=1, response_status="no_response_expired", accepted_units=0,
            response_closed_at=T0 + timedelta(hours=11),
        )

    # A true capacity probe is not tied to a specific customer request.
    probe_payload = _event("CAPACITY-PROBE", "pending").model_dump()
    probe_payload["request_id"] = None
    probe_payload["offer_context"] = "capacity_probe"
    probe = SupplierOfferEventRecord.model_validate(probe_payload)
    assert probe.request_id is None

    with pytest.raises(ValidationError, match="fulfilled status requires all accepted units"):
        _event(
            "BAD-FULFILLED", "accepted", requested_units=2, accepted_units=2,
            fulfillment_status="fulfilled", fulfilled_units=1,
        )


def test_estimator_uses_correct_denominators_and_excludes_non_owner_causes():
    rows = [
        _event("A1", "accepted", requested_units=2, accepted_units=2,
               fulfillment_status="fulfilled", fulfilled_units=2),
        _event("A2", "partially_accepted", requested_units=3, accepted_units=2,
               fulfillment_status="partially_fulfilled", fulfilled_units=1),
        _event("A3", "rejected", accepted_units=0),
        _event("A4", "no_response_expired", accepted_units=0),
        _event("A5", "customer_cancelled_before_response"),
        _event("A6", "withdrawn_by_platform"),
        _event("A7", "pending"),
        _event("A8", "unknown"),
        _event("A9", "accepted", accepted_units=1, fulfillment_status="owner_no_show", fulfilled_units=0),
        _event("A10", "accepted", accepted_units=1,
               fulfillment_status="customer_cancelled_after_acceptance", fulfilled_units=0),
    ]
    output = estimate_supplier_reliability(rows)
    overall = output.report.overall

    assert overall.offer_count_received == 10
    assert overall.response_eligible_offer_count == 6
    assert overall.response_observed_offer_count == 5
    assert overall.accepted_offer_count == 4
    assert overall.rejected_offer_count == 1
    assert overall.no_response_expired_offer_count == 1
    assert overall.pending_offer_count_excluded == 1
    assert overall.unknown_response_offer_count_excluded == 1
    assert overall.customer_cancelled_before_response_count_excluded == 1
    assert overall.withdrawn_offer_count_excluded == 1

    assert overall.response_rate == pytest.approx(5 / 6)
    assert overall.acceptance_given_response_rate == pytest.approx(4 / 5)
    assert overall.accepted_offer_rate == pytest.approx(4 / 6)
    assert overall.requested_units_in_eligible_offers == 9
    assert overall.accepted_units == 6
    assert overall.unit_acceptance_rate == pytest.approx(6 / 9)

    assert overall.accepted_fulfillment_resolved_offer_count == 3
    assert overall.fully_fulfilled_offer_count == 1
    assert overall.partially_fulfilled_offer_count == 1
    assert overall.owner_no_show_offer_count == 1
    assert overall.customer_cancelled_after_acceptance_count_excluded == 1
    assert overall.full_fulfillment_rate == pytest.approx(1 / 3)
    assert overall.owner_attributable_failure_rate == pytest.approx(1 / 3)
    assert overall.accepted_units_in_resolved_fulfillment == 5
    assert overall.fulfilled_units == 3
    assert overall.unit_fulfillment_rate == pytest.approx(3 / 5)

    assert overall.response_rate_ci_low is not None
    assert overall.response_rate_ci_low < overall.response_rate < overall.response_rate_ci_high
    assert overall.owner_attributable_failure_ci_high <= 1


def test_estimator_groups_by_owner_and_category_location():
    rows = [
        _event("G1", "accepted", accepted_units=1, fulfillment_status="fulfilled", fulfilled_units=1),
        _event("G2", "rejected", accepted_units=0, owner_id="OWN-2"),
        _event("G3", "no_response_expired", accepted_units=0, category="hospital_bed", location="ZONE-B"),
    ]
    output = estimate_supplier_reliability(rows)
    assert len(output.report.owner_summaries) == 2
    assert len(output.report.category_location_summaries) == 2
    assert len(output.report.offer_context_summaries) == 1
    assert len(output.report.owner_segment_summaries) == 3
    assert {row.scope for row in output.summaries} == {
        "overall", "owner", "offer_context", "equipment_category_location", "owner_equipment_category_location"
    }
    assert {row.offer_context for row in output.report.offer_context_summaries} == {"customer_selected_listing"}


def test_duplicate_offer_ids_are_rejected():
    row = _event("DUP", "rejected", accepted_units=0)
    with pytest.raises(ValueError, match="duplicate offer_id"):
        estimate_supplier_reliability([row, row])


def test_supplier_csv_round_trip_handles_optional_strict_integer_fields(tmp_path: Path):
    rows = [
        _event("CSV-A", "accepted", requested_units=2, accepted_units=2,
               fulfillment_status="fulfilled", fulfilled_units=2),
        _event("CSV-B", "pending"),
    ]
    path = tmp_path / "supplier_offer_events.csv"
    write_records_csv(path, rows)
    loaded = read_validated_csv(path, SupplierOfferEventRecord)
    assert loaded[0].accepted_units == 2
    assert loaded[0].fulfilled_units == 2
    assert loaded[1].accepted_units is None
    assert all(not line.endswith(",") for line in path.read_text(encoding="utf-8").splitlines())
    assert estimate_supplier_reliability(loaded).report.overall.accepted_units == 2


def test_capacity_probe_may_omit_request_but_customer_offer_may_not():
    payload = _event("CAPACITY-PROBE", "pending").model_dump()
    payload["request_id"] = None
    payload["offer_context"] = "capacity_probe"
    probe = SupplierOfferEventRecord.model_validate(payload)
    assert probe.request_id is None

    payload["offer_context"] = "customer_selected_listing"
    with pytest.raises(ValidationError, match="customer-linked offer contexts require request_id"):
        SupplierOfferEventRecord.model_validate(payload)


def test_synthetic_fixture_is_deterministic_and_estimable():
    first = generate_records()
    second = generate_records()
    assert len(first) == 1_200
    assert [row.model_dump(mode="json") for row in first] == [row.model_dump(mode="json") for row in second]
    result = estimate_supplier_reliability(
        first, data_provenance="synthetic", data_provenance_note="Synthetic fixture only"
    )
    assert result.report.overall.offer_count_received == 1_200
    assert result.report.overall.response_eligible_offer_count > 1_000
    assert result.report.overall.response_rate is not None
    assert result.report.overall.unit_fulfillment_rate is not None
    assert len(result.report.owner_summaries) == 40


def test_real_csv_runner_writes_auditable_outputs(tmp_path: Path):
    source = tmp_path / "supplier.csv"
    output_dir = tmp_path / "results"
    write_records_csv(source, generate_records()[:60])
    output = run_estimator(source, output_dir, "synthetic", "Test-only synthetic slice")
    report = json.loads((output_dir / "supplier_reliability_report.json").read_text())
    summary_csv = (output_dir / "supplier_reliability_summaries.csv").read_text()
    assert report["offer_count_received"] == 60
    assert report["data_provenance"] == "synthetic"
    assert len(report["input_data_sha256"]) == 64
    assert "response_rate" in summary_csv.splitlines()[0]
    assert output.report.overall.offer_count_received == 60


def test_offer_context_summary_requires_its_group_key():
    overall = estimate_supplier_reliability([_event("SCOPE", "rejected", accepted_units=0)]).report.overall
    payload = overall.model_dump()
    payload["scope"] = "offer_context"
    with pytest.raises(ValidationError, match="offer-context summaries require offer_context"):
        type(overall).model_validate(payload)
