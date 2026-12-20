from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from mepo.estimation.contracts import DemandRequestRecord, RentalDurationRecord
from mepo.estimation.temporal import (
    TemporalExposureRecord,
    estimate_temporal_arrival_profiles,
)
from mepo.simulation.calibration import apply_calibration_bundle, build_calibration_bundle
from mepo.simulation.contracts import (
    DurationSurvivalPoint,
    EventSimulationConfig,
    ListingChoiceWeight,
    SimulationListing,
    SimulationSegment,
)
from mepo.simulation.engine import _sample_kaplan_meier_duration, run_simulation


def _temporal_data(days: int = 14):
    start = date(2026, 1, 5)  # Monday; no DST transition in this interval.
    zone = ZoneInfo("Europe/Berlin")
    coverage = []
    requests = []
    index = 0
    for day in range(days):
        local_date = start + timedelta(days=day)
        for hour in range(24):
            coverage.append(TemporalExposureRecord(
                equipment_category="ventilator",
                location_id="ZONE-NORTH",
                local_date=local_date,
                hour_of_day=hour,
                observed_hours=1.0,
                timezone_name="Europe/Berlin",
            ))
            # One request per observed hour gives a perfectly flat profile.
            index += 1
            requests.append(DemandRequestRecord(
                request_id=f"REQ-{index:05d}",
                request_received_at=datetime.combine(local_date, time(hour, 30), tzinfo=zone),
                equipment_category="ventilator",
                location_id="ZONE-NORTH",
                outcome="other_or_unknown",
                source_channel="phone",
            ))
    return requests, coverage


def _duration_rows():
    base = datetime(2026, 1, 1, 10, tzinfo=ZoneInfo("Europe/Berlin"))
    rows = []
    for index, (days, status) in enumerate([(2, "returned"), (4, "returned"), (6, "ongoing")], start=1):
        common = dict(
            rental_id=f"RNT-{index}", request_id=f"REQ-{index}", asset_id=f"AST-{index}",
            listing_id="OWN-LISTING", equipment_category="ventilator", location_id="ZONE-NORTH",
            channel="owned_listing", delivered_at=base,
        )
        if status == "returned":
            rows.append(RentalDurationRecord(
                **common, actual_return_at=base + timedelta(days=days),
                termination_status="returned",
            ))
        else:
            rows.append(RentalDurationRecord(
                **common, observed_through_at=base + timedelta(days=days),
                termination_status="ongoing",
            ))
    return rows


def _config(*, duration_curve=None, extension_probability=0.0):
    segment = SimulationSegment(
        segment_id="VENT-NORTH", equipment_category="ventilator", service_zone_id="ZONE-NORTH",
        timezone_name="Europe/Berlin", arrivals_per_day=30,
        booking_lead_time_hours=4, supplier_response_cutoff_hours=1,
        no_purchase_probability=0,
        listing_choices=[ListingChoiceWeight(listing_id="OWN-LIST", probability=1)],
        rental_duration_mean_days=3, rental_duration_cv=0,
        extension_probability=extension_probability,
        extension_days_min=1, extension_days_max=1,
        start_weekday_index=0,
    )
    listing = SimulationListing(
        listing_id="OWN-LIST", segment_id="VENT-NORTH", channel="owned_listing",
        capacity_units=60, rental_amount_per_rental_toman=100_000,
        rental_duration_km_curve=duration_curve or [],
        duration_profile_source_note="test empirical KM profile" if duration_curve else None,
    )
    return EventSimulationConfig(
        scenario_id="calibration-test", policy_id="base", horizon_days=5, seed=121,
        simulation_start_date=date(2026, 1, 5),
        data_provenance="synthetic", data_provenance_note="test-only scenario",
        segments=[segment], listings=[listing],
    )


def test_temporal_profile_recovers_flat_profile_with_explicit_hourly_coverage():
    requests, coverage = _temporal_data()
    profiles = estimate_temporal_arrival_profiles(requests, coverage)
    assert len(profiles) == 1
    profile = profiles[0]
    assert profile.timezone_name == "Europe/Berlin"
    assert profile.requests_observed == 14 * 24
    assert profile.baseline_arrivals_per_day == pytest.approx(24.0, rel=1e-8)
    assert profile.hourly_arrival_multipliers == pytest.approx([1.0] * 24, abs=1e-8)
    assert profile.weekday_arrival_multipliers == pytest.approx([1.0] * 7, abs=1e-8)
    assert profile.converged


def test_temporal_profile_rejects_request_inside_unobserved_hour():
    requests, coverage = _temporal_data()
    target = requests[0]
    coverage = [
        row.model_copy(update={"observed_hours": 0.0})
        if row.local_date == target.request_received_at.date() and row.hour_of_day == target.request_received_at.hour
        else row
        for row in coverage
    ]
    with pytest.raises(ValueError, match="unobserved temporal cell"):
        estimate_temporal_arrival_profiles(requests, coverage)


def test_temporal_profile_rejects_missing_hour_exposure():
    requests, coverage = _temporal_data()
    coverage = [row for row in coverage if row.hour_of_day != 7]
    with pytest.raises(ValueError, match="no exposure for hours"):
        estimate_temporal_arrival_profiles(requests, coverage)


def test_temporal_coverage_rejects_invalid_iana_timezone():
    with pytest.raises(ValidationError, match="unknown IANA timezone"):
        TemporalExposureRecord(
            equipment_category="x", location_id="y", local_date=date(2026, 1, 1),
            hour_of_day=0, observed_hours=1, timezone_name="Mars/Olympus",
        )


def test_km_inverse_sampler_uses_event_mass_and_flags_residual_tail():
    curve = [
        DurationSurvivalPoint(duration_days=2, survival_probability=2 / 3),
        DurationSurvivalPoint(duration_days=4, survival_probability=1 / 3),
        DurationSurvivalPoint(duration_days=6, survival_probability=1 / 3),
    ]
    assert _sample_kaplan_meier_duration(curve, 0.1) == (2.0, False)
    assert _sample_kaplan_meier_duration(curve, 0.5) == (4.0, False)
    assert _sample_kaplan_meier_duration(curve, 0.9) == (6.0, True)


def test_simulation_counts_km_residual_survival_as_unresolved_not_returned():
    curve = [
        DurationSurvivalPoint(duration_days=1, survival_probability=0.5),
        DurationSurvivalPoint(duration_days=2, survival_probability=0.5),
    ]
    report = run_simulation(_config(duration_curve=curve), replications=8)
    metrics = report.aggregate_metrics
    assert metrics["rental_duration_tail_unresolved"].mean > 0
    assert metrics["active_rentals_at_horizon"].mean >= metrics["rental_duration_tail_unresolved"].mean


def test_empirical_km_profile_cannot_be_combined_with_extension_sampling():
    curve = [DurationSurvivalPoint(duration_days=1, survival_probability=0.0)]
    with pytest.raises(ValidationError, match="extension_probability must be zero"):
        _config(duration_curve=curve, extension_probability=0.2)


def test_build_and_apply_calibration_bundle_updates_time_and_listing_duration():
    requests, coverage = _temporal_data()
    bundle = build_calibration_bundle(
        requests, coverage, _duration_rows(),
        provenance_note="Synthetic fixture for unit tests.", data_provenance="synthetic",
    )
    assert len(bundle.temporal_profiles) == 1
    assert len(bundle.duration_profiles) == 1
    calibrated = apply_calibration_bundle(_config(), bundle, require_duration_profiles=True)
    assert calibrated.data_provenance == "synthetic"
    assert calibrated.segments[0].arrivals_per_day == pytest.approx(24.0)
    assert calibrated.segments[0].timezone_name == "Europe/Berlin"
    curve = calibrated.listings[0].rental_duration_km_curve
    assert curve
    assert curve[-1].survival_probability == pytest.approx(1 / 3)
    assert "empirical calibration applied" in calibrated.data_provenance_note
    assert calibrated.listings[0].duration_profile_source_note.startswith("Kaplan-Meier")


def test_calibration_apply_requires_static_category_and_zone_mapping():
    requests, coverage = _temporal_data()
    bundle = build_calibration_bundle(
        requests, coverage, _duration_rows(), provenance_note="test fixture", data_provenance="synthetic"
    )
    raw = _config().model_dump(mode="python")
    raw["segments"][0]["equipment_category"] = None
    raw["segments"][0]["service_zone_id"] = None
    unanchored = EventSimulationConfig.model_validate(raw)
    with pytest.raises(ValueError, match="must define equipment_category and service_zone_id"):
        apply_calibration_bundle(unanchored, bundle)


def test_simulation_start_date_must_match_weekday_anchor():
    raw = _config().model_dump(mode="python")
    raw["simulation_start_date"] = date(2026, 1, 6)
    with pytest.raises(ValidationError, match="must match simulation_start_date"):
        EventSimulationConfig.model_validate(raw)


def test_temporal_profile_returns_zero_base_with_neutral_unestimated_multipliers():
    _, coverage = _temporal_data(days=7)
    # Use a zero-event group directly: coverage is positive and complete.
    from mepo.estimation.temporal import estimate_temporal_arrival_profiles
    empty_profile = estimate_temporal_arrival_profiles([], coverage)
    assert empty_profile[0].baseline_arrivals_per_day == 0
    assert empty_profile[0].hourly_arrival_multipliers == [1.0] * 24
    assert empty_profile[0].weekday_arrival_multipliers == [1.0] * 7
    assert not empty_profile[0].converged


def test_temporal_coverage_can_represent_dst_fall_back_hour():
    row = TemporalExposureRecord(
        equipment_category="x", location_id="y", local_date=date(2026, 10, 25),
        hour_of_day=2, observed_hours=2.0, timezone_name="Europe/Berlin",
    )
    assert row.observed_hours == 2.0


def test_temporal_and_calibration_json_schemas_validate():
    import json
    from pathlib import Path
    import jsonschema

    requests, coverage = _temporal_data()
    bundle = build_calibration_bundle(
        requests, coverage, _duration_rows(), provenance_note="Synthetic schema fixture",
        data_provenance="synthetic",
    )
    schema = json.loads(Path("schemas/simulation/simulation_calibration_bundle.schema.json").read_text())
    jsonschema.validate(bundle.model_dump(mode="json"), schema)
    temporal_schema = json.loads(Path("schemas/estimation/temporal_arrival_profile_estimate.schema.json").read_text())
    jsonschema.validate(bundle.temporal_profiles[0].model_dump(mode="json"), temporal_schema)


def test_calibration_provenance_mixing_is_explicit():
    requests, coverage = _temporal_data()
    observed_bundle = build_calibration_bundle(
        requests, coverage, _duration_rows(), provenance_note="Observed source",
        data_provenance="observed",
    )
    synthetic_config = _config()
    mixed = apply_calibration_bundle(synthetic_config, observed_bundle, require_duration_profiles=True)
    assert mixed.data_provenance == "mixed"


def test_cli_calibration_bundle_builds_and_applies_to_config(tmp_path, monkeypatch):
    import json
    import sys
    from examples.simulation.calibrate_from_history import main
    from mepo.estimation.ingestion import write_records_csv

    requests, coverage = _temporal_data(days=7)
    request_path = tmp_path / "requests.csv"
    coverage_path = tmp_path / "coverage.csv"
    rentals_path = tmp_path / "rentals.csv"
    write_records_csv(request_path, requests)
    write_records_csv(coverage_path, coverage)
    write_records_csv(rentals_path, _duration_rows())
    bundle_path = tmp_path / "bundle.json"
    config_input = tmp_path / "config.json"
    config_output = tmp_path / "calibrated.json"
    config_input.write_text(_config().model_dump_json(indent=2), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "calibrate_from_history", "--requests", str(request_path),
        "--temporal-coverage", str(coverage_path), "--rentals", str(rentals_path),
        "--data-provenance", "synthetic", "--provenance-note", "Generated test fixture",
        "--output-bundle", str(bundle_path), "--config-input", str(config_input),
        "--config-output", str(config_output), "--require-duration-profiles",
    ])
    main()
    assert bundle_path.exists() and config_output.exists()
    bundle_payload = json.loads(bundle_path.read_text())
    assert {item["source_role"] for item in bundle_payload["source_artifacts"]} == {
        "demand_requests", "temporal_hourly_coverage", "rental_episodes"
    }
    import hashlib
    expected_hashes = {
        "demand_requests": hashlib.sha256(request_path.read_bytes()).hexdigest(),
        "temporal_hourly_coverage": hashlib.sha256(coverage_path.read_bytes()).hexdigest(),
        "rental_episodes": hashlib.sha256(rentals_path.read_bytes()).hexdigest(),
    }
    assert {item["source_role"]: item["sha256"] for item in bundle_payload["source_artifacts"]} == expected_hashes
    assert {item["source_role"]: item["row_count"] for item in bundle_payload["source_artifacts"]} == {
        "demand_requests": len(requests),
        "temporal_hourly_coverage": len(coverage),
        "rental_episodes": len(_duration_rows()),
    }
    from mepo.simulation.contracts import EventSimulationConfig
    result = EventSimulationConfig.model_validate(json.loads(config_output.read_text()))
    assert result.data_provenance == "synthetic"
    assert result.listings[0].rental_duration_km_curve


def test_temporal_estimator_rejects_disconnected_weekday_hour_exposure_design():
    _, coverage = _temporal_data(days=14)
    disconnected = []
    for row in coverage:
        day = row.local_date.weekday()
        hour = row.hour_of_day
        observed = (hour < 12) if day < 3 else (hour >= 12)
        disconnected.append(row.model_copy(update={"observed_hours": 1.0 if observed else 0.0}))
    requests = []
    from datetime import time
    from zoneinfo import ZoneInfo
    zone = ZoneInfo("Europe/Berlin")
    index = 0
    for row in disconnected:
        if row.observed_hours > 0:
            index += 1
            requests.append(DemandRequestRecord(
                request_id=f"DISC-{index}",
                request_received_at=datetime.combine(row.local_date, time(row.hour_of_day, 10), tzinfo=zone),
                equipment_category=row.equipment_category, location_id=row.location_id,
                outcome="other_or_unknown", source_channel="phone",
            ))
    with pytest.raises(ValueError, match="disconnected"):
        estimate_temporal_arrival_profiles(requests, disconnected)


def test_temporal_estimator_separates_hour_and_weekday_main_effects():
    import numpy as np
    rng = np.random.default_rng(42)
    start = date(2026, 1, 5)
    zone = ZoneInfo("Europe/Berlin")
    hourly_true = np.array([0.5] * 6 + [1.0] * 12 + [1.5] * 6, dtype=float)
    hourly_true /= hourly_true.mean()
    weekday_true = np.array([0.8, 1.0, 1.1, 1.1, 1.2, 1.1, 0.7], dtype=float)
    weekday_true /= weekday_true.mean()
    requests, coverage = [], []
    index = 0
    for day_offset in range(28):
        local_date = start + timedelta(days=day_offset)
        for hour in range(24):
            coverage.append(TemporalExposureRecord(
                equipment_category="ventilator", location_id="ZONE-NORTH",
                local_date=local_date, hour_of_day=hour, observed_hours=1,
                timezone_name="Europe/Berlin",
            ))
            count = int(rng.poisson(0.9 * hourly_true[hour] * weekday_true[local_date.weekday()]))
            for occurrence in range(count):
                index += 1
                requests.append(DemandRequestRecord(
                    request_id=f"FIT-{index}",
                    request_received_at=datetime.combine(
                        local_date, time(hour, 5 + occurrence), tzinfo=zone
                    ),
                    equipment_category="ventilator", location_id="ZONE-NORTH",
                    outcome="other_or_unknown", source_channel="phone",
                ))
    estimate = estimate_temporal_arrival_profiles(requests, coverage)[0]
    assert estimate.converged
    assert estimate.hourly_arrival_multipliers[0] < estimate.hourly_arrival_multipliers[20]
    assert estimate.weekday_arrival_multipliers[0] > estimate.weekday_arrival_multipliers[6]
    assert sum(estimate.hourly_arrival_multipliers) / 24 == pytest.approx(1.0)
    assert sum(estimate.weekday_arrival_multipliers) / 7 == pytest.approx(1.0)



def test_dst_fall_back_fold_timestamps_are_both_counted_in_same_local_hour():
    zone = ZoneInfo("Europe/Berlin")
    start = date(2026, 10, 19)  # Monday; contains the 2026 fall-back Sunday.
    coverage = []
    for offset in range(7):
        local_date = start + timedelta(days=offset)
        for hour in range(24):
            coverage.append(TemporalExposureRecord(
                equipment_category="ventilator", location_id="ZONE-NORTH",
                local_date=local_date, hour_of_day=hour,
                observed_hours=2.0 if (local_date == date(2026, 10, 25) and hour == 2) else 1.0,
                timezone_name="Europe/Berlin",
            ))
    repeated_hour = date(2026, 10, 25)
    requests = [
        DemandRequestRecord(
            request_id="DST-FOLD-0",
            request_received_at=datetime(2026, 10, 25, 2, 30, tzinfo=zone, fold=0),
            equipment_category="ventilator", location_id="ZONE-NORTH",
            outcome="other_or_unknown", source_channel="phone",
        ),
        DemandRequestRecord(
            request_id="DST-FOLD-1",
            request_received_at=datetime(2026, 10, 25, 2, 30, tzinfo=zone, fold=1),
            equipment_category="ventilator", location_id="ZONE-NORTH",
            outcome="other_or_unknown", source_channel="phone",
        ),
    ]
    profile = estimate_temporal_arrival_profiles(requests, coverage)[0]
    assert profile.requests_observed == 2
    assert profile.request_counts_by_hour[2] == 2
    assert profile.exposure_hours_by_hour[2] == pytest.approx(8.0)



def test_nonconverged_temporal_fit_is_explicitly_flagged():
    import numpy as np
    rng = np.random.default_rng(42)
    start = date(2026, 1, 5)
    zone = ZoneInfo("Europe/Berlin")
    coverage, requests = [], []
    index = 0
    for day_offset in range(28):
        local_date = start + timedelta(days=day_offset)
        for hour in range(24):
            coverage.append(TemporalExposureRecord(
                equipment_category="ventilator", location_id="ZONE-NORTH",
                local_date=local_date, hour_of_day=hour, observed_hours=1.0,
                timezone_name="Europe/Berlin",
            ))
            intensity = 0.5 if hour < 6 else (2.0 if hour >= 18 else 1.0)
            for occurrence in range(int(rng.poisson(intensity))):
                index += 1
                requests.append(DemandRequestRecord(
                    request_id=f"NONCONV-{index}",
                    request_received_at=datetime.combine(
                        local_date, time(hour, 5 + occurrence), tzinfo=zone
                    ),
                    equipment_category="ventilator", location_id="ZONE-NORTH",
                    outcome="other_or_unknown", source_channel="phone",
                ))
    profile = estimate_temporal_arrival_profiles(
        requests, coverage, max_iterations=1, tolerance=1e-14
    )[0]
    assert not profile.converged
    assert any("did not converge" in limitation for limitation in profile.limitations)


def test_dst_fall_back_fold_timestamps_are_both_counted_in_same_local_hour():
    zone = ZoneInfo("Europe/Berlin")
    start = date(2026, 10, 19)  # Monday; contains the 2026 fall-back Sunday.
    coverage = []
    for offset in range(7):
        local_date = start + timedelta(days=offset)
        for hour in range(24):
            coverage.append(TemporalExposureRecord(
                equipment_category="ventilator", location_id="ZONE-NORTH",
                local_date=local_date, hour_of_day=hour,
                observed_hours=2.0 if (local_date == date(2026, 10, 25) and hour == 2) else 1.0,
                timezone_name="Europe/Berlin",
            ))
    requests = [
        DemandRequestRecord(
            request_id="DST-FOLD-0",
            request_received_at=datetime(2026, 10, 25, 2, 30, tzinfo=zone, fold=0),
            equipment_category="ventilator", location_id="ZONE-NORTH",
            outcome="other_or_unknown", source_channel="phone",
        ),
        DemandRequestRecord(
            request_id="DST-FOLD-1",
            request_received_at=datetime(2026, 10, 25, 2, 30, tzinfo=zone, fold=1),
            equipment_category="ventilator", location_id="ZONE-NORTH",
            outcome="other_or_unknown", source_channel="phone",
        ),
    ]
    profile = estimate_temporal_arrival_profiles(requests, coverage)[0]
    assert profile.requests_observed == 2
    assert profile.request_counts_by_hour[2] == 2
    assert profile.exposure_hours_by_hour[2] == pytest.approx(8.0)


def test_apply_calibration_rejects_nonconverged_profile_without_explicit_override():
    requests, coverage = _temporal_data()
    bundle = build_calibration_bundle(
        requests, coverage, _duration_rows(), provenance_note="Synthetic fixture",
        data_provenance="synthetic",
    )
    provisional_profile = bundle.temporal_profiles[0].model_copy(update={
        "converged": False,
        "limitations": ["test non-converged profile"],
    })
    provisional = bundle.model_copy(update={"temporal_profiles": [provisional_profile]})
    with pytest.raises(ValueError, match="did not converge"):
        apply_calibration_bundle(_config(), provisional)
    applied = apply_calibration_bundle(
        _config(), provisional, allow_nonconverged_temporal_profiles=True
    )
    assert applied.segments[0].arrivals_per_day > 0
    assert "explicitly accepted non-converged temporal profiles" in applied.data_provenance_note


def test_duration_calibration_contract_rejects_inconsistent_km_tail():
    from mepo.simulation.calibration import DurationCalibrationProfile
    with pytest.raises(ValidationError, match="tail_survival_probability"):
        DurationCalibrationProfile(
            equipment_category="ventilator", location_id="ZONE-NORTH", channel="owned_listing",
            observations=3, completed_returns=2, right_censored_rentals=1,
            median_duration_days=3.0, restricted_mean_duration_days=3.0,
            restriction_horizon_days=6.0,
            survival_curve=[
                DurationSurvivalPoint(duration_days=2.0, survival_probability=0.66),
                DurationSurvivalPoint(duration_days=6.0, survival_probability=0.33),
            ],
            tail_survival_probability=0.9, source_note="test",
        )


def test_zero_request_calibration_window_is_allowed_with_explicit_bundle_warning():
    _, coverage = _temporal_data(days=7)
    bundle = build_calibration_bundle(
        [], coverage, [], provenance_note="Synthetic zero-request test window",
        data_provenance="synthetic",
    )
    assert bundle.temporal_profiles[0].baseline_arrivals_per_day == 0
    assert any("No requests observed" in warning for warning in bundle.warnings)
    applied = apply_calibration_bundle(_config(), bundle)
    assert applied.segments[0].arrivals_per_day == 0
    assert "No requests observed" in applied.data_provenance_note
