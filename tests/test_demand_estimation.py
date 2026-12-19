from datetime import date, datetime, timedelta, timezone

import pytest

from mepo.estimation.contracts import DemandRequestRecord
from mepo.estimation.demand import estimate_monthly_demand

TZ = timezone(timedelta(hours=3, minutes=30))


def make_request(request_id, day, outcome, category="bilirubin_device", location="central"):
    selected = outcome == "converted_to_rental"
    return DemandRequestRecord(
        request_id=request_id,
        request_received_at=datetime(2026, 1, day, 10, 0, tzinfo=TZ),
        equipment_category=category,
        location_id=location,
        outcome=outcome,
        selected_listing_id=("L-1" if selected else None),
        selected_channel=("owned_listing" if selected else None),
        quoted_rental_amount_toman=(300000 if selected else None),
        quoted_delivery_fee_toman=(50000 if selected else None),
        source_channel="phone",
    )


def test_monthly_demand_counts_all_intent_not_only_converted():
    requests = [
        make_request("R1", 1, "converted_to_rental"),
        make_request("R2", 2, "lost_no_availability"),
        make_request("R3", 3, "lost_price"),
    ]
    estimate = estimate_monthly_demand(
        requests,
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 2, 1),
    )[0]
    assert estimate.request_count == 3
    assert estimate.converted_count == 1
    assert estimate.unavailable_loss_count == 1
    assert estimate.price_loss_count == 1
    assert estimate.requests_per_30_days == pytest.approx(3 / 31 * 30)
    assert 0 < estimate.poisson_ci_low_per_30_days < estimate.requests_per_30_days
    assert estimate.poisson_ci_high_per_30_days > estimate.requests_per_30_days


def test_zero_demand_segment_is_retained_when_explicitly_supplied():
    estimates = estimate_monthly_demand(
        [],
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 2, 1),
        segments=[("hospital_bed", "west")],
    )
    assert len(estimates) == 1
    assert estimates[0].request_count == 0
    assert estimates[0].requests_per_30_days == 0
    assert estimates[0].poisson_ci_high_per_30_days > 0


def test_duplicate_request_ids_are_rejected():
    rows = [make_request("R1", 1, "lost_price"), make_request("R1", 2, "lost_price")]
    with pytest.raises(ValueError, match="duplicate request_id"):
        estimate_monthly_demand(
            rows,
            observation_start=date(2026, 1, 1),
            observation_end_exclusive=date(2026, 2, 1),
        )


def test_end_exclusive_boundary_is_enforced():
    row = DemandRequestRecord(
        request_id="R1", request_received_at=datetime(2026, 2, 1, tzinfo=TZ),
        equipment_category="bilirubin_device", location_id="central", outcome="lost_price",
        source_channel="phone",
    )
    with pytest.raises(ValueError, match="inside the declared observation window"):
        estimate_monthly_demand(
            [row], observation_start=date(2026, 1, 1), observation_end_exclusive=date(2026, 2, 1)
        )


def test_monthly_series_contains_zero_months():
    rows = [make_request("R1", 2, "lost_price")]
    estimates = estimate_monthly_demand(
        rows,
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 3, 1),
    )
    assert [row.request_count for row in estimates] == [1, 0]


def test_partial_coverage_uses_observed_exposure_not_full_month():
    rows = [
        make_request("R1", 1, "lost_price"),
        make_request("R2", 2, "lost_no_availability"),
        make_request("R3", 3, "converted_to_rental"),
    ]
    estimate = estimate_monthly_demand(
        rows,
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 2, 1),
        exposure_days_by_segment_month={("bilirubin_device", "central", date(2026, 1, 1)): 15},
    )[0]
    assert estimate.coverage_status == "partial"
    assert estimate.coverage_fraction == pytest.approx(15 / 31)
    assert estimate.requests_per_30_days == pytest.approx(3 / 15 * 30)


def test_not_observed_month_is_not_reported_as_zero_demand():
    estimates = estimate_monthly_demand(
        [],
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 2, 1),
        segments=[("hospital_bed", "west")],
        exposure_days_by_segment_month={},
    )
    row = estimates[0]
    assert row.coverage_status == "not_observed"
    assert row.request_count == 0
    assert row.requests_per_30_days is None
    assert row.poisson_ci_high_per_30_days is None


def test_requests_cannot_exist_in_zero_exposure_period():
    rows = [make_request("R1", 1, "lost_price")]
    with pytest.raises(ValueError, match="requests exist but exposure is zero"):
        estimate_monthly_demand(
            rows,
            observation_start=date(2026, 1, 1),
            observation_end_exclusive=date(2026, 2, 1),
            exposure_days_by_segment_month={},
        )


def test_partial_calendar_month_uses_only_declared_observed_exposure_days():
    from datetime import date
    from mepo.estimation.demand import estimate_monthly_demand
    from mepo.estimation.contracts import DemandRequestRecord
    from datetime import datetime, timezone

    rows = [
        DemandRequestRecord(
            request_id=f"P-{i}",
            request_received_at=datetime(2026, 1, 10 + i, 12, tzinfo=timezone.utc),
            equipment_category="bilirubin_device", location_id="central",
            outcome="lost_no_availability", source_channel="phone",
        )
        for i in range(5)
    ]
    estimate = estimate_monthly_demand(
        rows,
        observation_start=date(2026, 1, 10),
        observation_end_exclusive=date(2026, 1, 21),
        segments=[("bilirubin_device", "central")],
        exposure_days_by_segment_month={("bilirubin_device", "central", date(2026, 1, 1)): 11},
    )[0]
    assert estimate.calendar_days == 11
    assert estimate.exposure_days == 11
    assert estimate.requests_per_30_days == pytest.approx(5 / 11 * 30)


def test_partial_month_rejects_exposure_days_beyond_declared_window():
    from datetime import date, datetime, timezone
    from mepo.estimation.demand import estimate_monthly_demand
    from mepo.estimation.contracts import DemandRequestRecord

    row = DemandRequestRecord(
        request_id="P-1", request_received_at=datetime(2026, 1, 10, 12, tzinfo=timezone.utc),
        equipment_category="bilirubin_device", location_id="central",
        outcome="lost_no_availability", source_channel="phone",
    )
    with pytest.raises(ValueError, match="invalid observed exposure days"):
        estimate_monthly_demand(
            [row], observation_start=date(2026, 1, 10), observation_end_exclusive=date(2026, 1, 21),
            segments=[("bilirubin_device", "central")],
            exposure_days_by_segment_month={("bilirubin_device", "central", date(2026, 1, 1)): 12},
        )
