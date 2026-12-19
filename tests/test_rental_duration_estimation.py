from datetime import datetime, timedelta, timezone

import pytest

from mepo.estimation.contracts import RentalDurationRecord
from mepo.estimation.duration import grouped_kaplan_meier, kaplan_meier

TZ = timezone(timedelta(hours=3, minutes=30))


def episode(rental_id, days, returned=True, channel="owned_listing", category="bilirubin_device", location="central"):
    delivered = datetime(2026, 1, 1, tzinfo=TZ)
    end = delivered + timedelta(days=days)
    return RentalDurationRecord(
        rental_id=rental_id,
        request_id=f"REQ-{rental_id}",
        asset_id=f"A-{rental_id}",
        listing_id=f"L-{rental_id}",
        equipment_category=category,
        location_id=location,
        channel=channel,
        delivered_at=delivered,
        actual_return_at=end if returned else None,
        observed_through_at=None if returned else end,
        termination_status="returned" if returned else "ongoing",
    )


def test_kaplan_meier_hand_calculated_with_one_censored_episode():
    result = kaplan_meier([
        episode("1", 1, True),
        episode("2", 2, True),
        episode("3", 2, False),
    ], restriction_horizon_days=2)
    assert result.observations == 3
    assert result.completed_returns == 2
    assert result.right_censored_rentals == 1
    assert result.median_duration_days == pytest.approx(2)
    assert result.restricted_mean_duration_days == pytest.approx(5 / 3)
    day_1 = next(point for point in result.survival_curve if point.duration_days == 1)
    day_2 = next(point for point in result.survival_curve if point.duration_days == 2)
    assert day_1.survival_probability == pytest.approx(2 / 3)
    assert day_2.survival_probability == pytest.approx(1 / 3)


def test_all_censored_data_has_no_estimable_median():
    result = kaplan_meier([
        episode("1", 2, False),
        episode("2", 3, False),
    ], restriction_horizon_days=3)
    assert result.median_duration_days is None
    assert result.restricted_mean_duration_days == pytest.approx(3)


def test_grouped_km_separates_channel_and_segment():
    results = grouped_kaplan_meier([
        episode("1", 2, True, channel="owned_listing"),
        episode("2", 4, True, channel="third_party_listing"),
    ], restriction_horizon_days=2)
    assert len(results) == 2
    assert {row.channel for row in results} == {"owned_listing", "third_party_listing"}


def test_km_rejects_mixed_groups_in_single_group_function():
    with pytest.raises(ValueError, match="one category/location/channel group"):
        kaplan_meier([
            episode("1", 2, True, channel="owned_listing"),
            episode("2", 4, True, channel="third_party_listing"),
        ])


def test_km_rejects_restriction_horizon_beyond_observed_followup():
    with pytest.raises(ValueError, match="cannot exceed the maximum observed follow-up"):
        kaplan_meier([episode("1", 2, True), episode("2", 3, False)], restriction_horizon_days=4)


def test_km_rejects_non_finite_restriction_horizon():
    with pytest.raises(ValueError, match="finite and positive"):
        kaplan_meier([episode("1", 2, True)], restriction_horizon_days=float("nan"))
