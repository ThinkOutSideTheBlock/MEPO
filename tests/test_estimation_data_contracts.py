from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from mepo.estimation.contracts import (
    DemandRequestRecord,
    ListingExposureRecord,
    RentalDurationRecord,
    validate_choice_sets,
)
from mepo.estimation.ingestion import CSVValidationError, read_validated_csv

TZ = timezone(timedelta(hours=3, minutes=30))


def demand_payload(**overrides):
    payload = {
        "request_id": "REQ-1",
        "request_received_at": datetime(2026, 1, 1, 10, 0, tzinfo=TZ),
        "equipment_category": "bilirubin_device",
        "location_id": "central",
        "requested_start_at": datetime(2026, 1, 2, 10, 0, tzinfo=TZ),
        "requested_duration_days": 3,
        "outcome": "converted_to_rental",
        "selected_listing_id": "LST-1",
        "selected_channel": "owned_listing",
        "quoted_rental_amount_toman": 900000,
        "quoted_delivery_fee_toman": 100000,
        "source_channel": "phone",
    }
    payload.update(overrides)
    return payload


def test_demand_request_requires_explicit_selected_channel_pair():
    with pytest.raises(ValidationError):
        DemandRequestRecord.model_validate(demand_payload(selected_channel=None))


def test_demand_request_rejects_naive_timestamp():
    with pytest.raises(ValidationError):
        DemandRequestRecord.model_validate(demand_payload(request_received_at=datetime(2026, 1, 1)))


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True])
def test_demand_request_rejects_nonfinite_or_boolean_money(bad):
    with pytest.raises(ValidationError):
        DemandRequestRecord.model_validate(demand_payload(quoted_rental_amount_toman=bad))


def test_rental_duration_active_episode_requires_censoring_cutoff():
    payload = {
        "rental_id": "R-1", "request_id": "REQ-1", "asset_id": "A-1", "listing_id": "L-1",
        "equipment_category": "bilirubin_device", "location_id": "central", "channel": "owned_listing",
        "delivered_at": datetime(2026, 1, 1, tzinfo=TZ),
    }
    with pytest.raises(ValidationError):
        RentalDurationRecord.model_validate(payload)


def exposure(**overrides):
    payload = {
        "choice_set_id": "CS-1", "decision_resolution": "selected",
        "exposed_at": datetime(2026, 1, 1, tzinfo=TZ),
        "equipment_category": "bilirubin_device", "location_id": "central",
        "listing_id": "L-1", "channel": "owned_listing", "displayed": True, "chosen": True,
        "displayed_rank": 1, "quoted_rental_amount_toman": 300000,
        "quoted_delivery_fee_toman": 50000, "platform_service_fee_toman": 0,
        "refundable_deposit_toman": 100000, "quoted_total_toman": 350000, "expected_delivery_hours": 4,
        "availability_confirmed_at_exposure": True, "quality_verified_at_exposure": True,
    }
    payload.update(overrides)
    return ListingExposureRecord.model_validate(payload)


def test_choice_set_allows_at_most_one_chosen_listing():
    first = exposure()
    second = exposure(listing_id="L-2", channel="third_party_listing", chosen=True, displayed_rank=2)
    with pytest.raises(ValueError, match="more than one selected"):
        validate_choice_sets([first, second])


def test_choice_set_rejects_choice_not_displayed():
    with pytest.raises(ValidationError):
        exposure(displayed=False, chosen=True)


def test_csv_ingestion_reports_row_number_and_validation_error(tmp_path):
    path = tmp_path / "requests.csv"
    path.write_text(
        "request_id,customer_anon_id,request_received_at,equipment_category,location_id,requested_start_at,requested_duration_days,outcome,selected_listing_id,selected_channel,quoted_rental_amount_toman,quoted_delivery_fee_toman,source_channel,lost_reason_note\n"
        "REQ-1,,2026-01-01T10:00:00+03:30,bilirubin_device,central,,3,lost_no_availability,,,,phone,\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="row 2"):
        read_validated_csv(path, DemandRequestRecord)


def test_choice_set_rejects_mixed_customer_intents_and_exposure_moments():
    first = exposure()
    second = exposure(listing_id="L-2", chosen=False, displayed_rank=2, customer_anon_id="OTHER")
    with pytest.raises(ValueError, match="mixes different customer intents"):
        validate_choice_sets([first, second])


def test_choice_set_rejects_duplicate_displayed_ranks():
    first = exposure()
    second = exposure(listing_id="L-2", chosen=False, displayed_rank=1)
    with pytest.raises(ValueError, match="duplicate displayed ranks"):
        validate_choice_sets([first, second])


def test_choice_set_rejects_unshown_alternatives():
    first = exposure()
    second = exposure(listing_id="L-2", chosen=False, displayed=False, displayed_rank=2)
    with pytest.raises(ValueError, match="unshown alternative"):
        validate_choice_sets([first, second])
