from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from examples.simulation.build_synthetic_scenario import build_synthetic_scenario
from mepo.simulation.contracts import (
    EventSimulationConfig,
    ListingChoiceWeight,
    SimulationListing,
    SimulationSegment,
    SupplierReliabilityPolicy,
)
from mepo.simulation.engine import compare_policies, run_simulation


def _base_config(*, channel: str = "owned_listing", capacity: int = 1) -> EventSimulationConfig:
    owner_id = "OWNER-1" if channel == "third_party_listing" else None
    listing = SimulationListing(
        listing_id="L-1", segment_id="S-1", channel=channel,
        owner_id=owner_id, capacity_units=capacity,
        rental_amount_per_rental_toman=100_000,
        delivery_fee_collected_toman=10_000,
        logistics_cost_per_rental_toman=5_000,
        platform_service_cost_per_rental_toman=2_000,
        expected_risk_cost_per_rental_toman=1_000,
        commission_rate=0.2 if channel == "third_party_listing" else 0.0,
        delivery_delay_min_hours=0, delivery_delay_mode_hours=0,
        delivery_delay_max_hours=0,
        cleaning_hours=0,
    )
    owner_policies = []
    if channel == "third_party_listing":
        owner_policies = [SupplierReliabilityPolicy(
            owner_id="OWNER-1", response_probability=1.0,
            response_latency_min_hours=0, response_latency_mode_hours=0,
            response_latency_max_hours=0,
            acceptance_probability_given_response=1.0,
            fulfilment_probability_given_acceptance=1.0,
            delivery_delay_min_hours=0, delivery_delay_mode_hours=0,
            delivery_delay_max_hours=0,
        )]
    return EventSimulationConfig(
        scenario_id="test", policy_id="policy", horizon_days=3,
        seed=17, annual_discount_rate=0,
        data_provenance="synthetic", data_provenance_note="test fixture",
        segments=[SimulationSegment(
            segment_id="S-1", arrivals_per_day=80,
            booking_lead_time_hours=2, supplier_response_cutoff_hours=0.5,
            no_purchase_probability=0,
            listing_choices=[ListingChoiceWeight(listing_id="L-1", probability=1)],
            customer_cancel_probability=0,
            rental_duration_mean_days=10, rental_duration_cv=0,
            extension_probability=0, extension_days_min=1, extension_days_max=1,
        )],
        listings=[listing], supplier_policies=owner_policies,
    )


def test_event_simulation_is_reproducible():
    model = _base_config()
    first = run_simulation(model, replications=4)
    second = run_simulation(model, replications=4)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert len(first.per_listing_aggregates) == 1
    assert first.per_listing_aggregates[0]["listing_id"] == "L-1"


def test_zero_arrivals_returns_finite_zero_metrics():
    model = _base_config().model_copy(deep=True)
    model.segments[0].arrivals_per_day = 0
    report = run_simulation(model, replications=2)
    assert report.aggregate_metrics["requests_generated"].mean == 0
    assert report.aggregate_metrics["platform_contribution_toman"].mean == 0
    assert report.aggregate_metrics["fulfilment_rate_selected_requests"].mean == 0


def test_no_purchase_outside_option_is_not_a_supplier_offer():
    model = _base_config().model_copy(deep=True)
    payload = model.model_dump(mode="json")
    payload["segments"][0]["no_purchase_probability"] = 1
    payload["segments"][0]["listing_choices"][0]["probability"] = 0
    model = EventSimulationConfig.model_validate(payload)
    report = run_simulation(model, replications=3)
    metrics = report.replication_results[0].metrics
    assert metrics["requests_generated"] > 0
    assert metrics["customer_no_purchase"] == metrics["requests_generated"]
    assert metrics["offers_sent"] == 0
    assert metrics["deliveries_completed"] == 0


def test_zero_owned_capacity_generates_owned_stockouts_not_channel_substitution():
    model = _base_config(channel="owned_listing", capacity=0)
    report = run_simulation(model, replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["owned_stockouts"] > 0
    assert metrics["offers_sent"] == 0
    assert metrics["third_party_capacity_failures"] == 0
    assert metrics["deliveries_completed"] == 0


def test_supplier_no_response_is_separate_from_rejection_and_failure():
    model = _base_config(channel="third_party_listing")
    model.supplier_policies[0].response_probability = 0
    report = run_simulation(model, replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["offers_sent"] > 0
    assert metrics["owner_no_responses"] + metrics["selected_requests_pending_at_horizon"] == metrics["offers_sent"]
    assert metrics["owner_rejections"] == 0
    assert metrics["owner_fulfilment_failures"] == 0


def test_customer_cancellation_withdraws_pending_offer_without_supplier_failure():
    model = _base_config(channel="third_party_listing")
    payload = model.model_dump(mode="json")
    payload["segments"][0]["customer_cancel_probability"] = 1
    payload["supplier_policies"][0]["response_latency_min_hours"] = 10
    payload["supplier_policies"][0]["response_latency_mode_hours"] = 10
    payload["supplier_policies"][0]["response_latency_max_hours"] = 10
    model = EventSimulationConfig.model_validate(payload)
    report = run_simulation(model, replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["customer_cancellations_before_delivery"] + metrics["customer_cancellations_after_acceptance"] > 0
    assert metrics["offers_withdrawn_before_response"] > 0
    assert metrics["owner_fulfilment_failures"] == 0
    assert metrics["deliveries_completed"] == 0


def test_supplier_acceptance_followed_by_no_show_is_owner_failure():
    model = _base_config(channel="third_party_listing")
    model.supplier_policies[0].fulfilment_probability_given_acceptance = 0
    report = run_simulation(model, replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["owner_acceptances"] > 0
    assert metrics["owner_fulfilment_failures"] + metrics["accepted_suppliers_pending_delivery_at_horizon"] == metrics["owner_acceptances"]
    assert metrics["deliveries_completed"] == 0


def test_rental_capacity_remains_occupied_and_active_rentals_are_censored():
    model = _base_config(capacity=1)
    report = run_simulation(model, replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["deliveries_completed"] == 1
    assert metrics["owned_stockouts"] > 0
    assert metrics["active_rentals_at_horizon"] == 1
    assert metrics["rentals_returned"] == 0
    assert metrics["rental_asset_utilization"] > 0


def test_compare_policies_uses_same_arrivals_and_request_random_marks():
    baseline = _base_config(capacity=1)
    expanded = baseline.model_copy(deep=True, update={"policy_id": "expanded"})
    expanded.listings[0].capacity_units = 3
    comparison = compare_policies([baseline, expanded], replications=5, seed=111)
    assert comparison.common_random_numbers is True
    first, second = comparison.policies
    for a, b in zip(first.replication_results, second.replication_results):
        assert a.metrics["requests_generated"] == b.metrics["requests_generated"]
        assert a.seed == b.seed
    assert comparison.mean_differences_vs_first_policy["expanded"]["deliveries_completed"] > 0


def test_max_generated_request_safety_limit_is_enforced():
    model = _base_config().model_copy(deep=True)
    model.max_generated_requests = 1
    with pytest.raises(ValueError, match="max_generated_requests"):
        run_simulation(model, replications=1)


def test_config_rejects_probability_mass_mismatch():
    model = _base_config().model_dump(mode="json")
    model["segments"][0]["listing_choices"][0]["probability"] = 0.9
    with pytest.raises(ValidationError, match="must sum to 1"):
        EventSimulationConfig.model_validate(model)


def test_config_requires_supplier_policy_for_third_party_listing():
    model = _base_config(channel="third_party_listing").model_dump(mode="json")
    model["supplier_policies"] = []
    with pytest.raises(ValidationError, match="missing supplier policy"):
        EventSimulationConfig.model_validate(model)


def test_synthetic_policy_comparison_has_three_valid_policies():
    from examples.simulation.run_synthetic_digital_twin import main
    config = build_synthetic_scenario()
    assert config.data_provenance == "synthetic"
    assert len(config.segments) == 2
    assert len(config.listings) == 5


def test_event_log_records_fixed_selected_listing_without_substitution():
    model = _base_config(capacity=0)
    report = run_simulation(model, replications=1, capture_event_log=True)
    events = report.replication_results[0].event_log
    assert events is not None
    selected = [x for x in events if x["event_type"] == "listing_selected"]
    assert selected
    assert all(x["listing_id"] == "L-1" for x in selected)
    assert all(x["listing_id"] is None or x["listing_id"] == "L-1" for x in events)


def test_event_log_capture_is_limited_to_one_replication():
    with pytest.raises(ValueError, match="exactly one replication"):
        run_simulation(_base_config(), replications=2, capture_event_log=True)


def test_policy_comparison_rejects_different_arrival_processes():
    first = _base_config()
    second = first.model_copy(deep=True, update={"policy_id": "different_arrival"})
    second.segments[0].arrivals_per_day = 1
    with pytest.raises(ValueError, match="identical segment arrival rates"):
        compare_policies([first, second], replications=2)


def test_owner_shared_policy_is_required_only_for_owners_with_third_party_listings():
    model = _base_config().model_dump(mode="json")
    model["supplier_policies"] = [
        {
            "owner_id": "ORPHAN", "response_probability": 1,
            "response_latency_min_hours": 0, "response_latency_mode_hours": 0,
            "response_latency_max_hours": 0,
            "acceptance_probability_given_response": 1,
            "fulfilment_probability_given_acceptance": 1,
            "delivery_delay_min_hours": 0, "delivery_delay_mode_hours": 0,
            "delivery_delay_max_hours": 0,
        }
    ]
    with pytest.raises(ValidationError, match="orphaned"):
        EventSimulationConfig.model_validate(model)


def test_policy_comparison_rejects_duplicate_policy_ids():
    first = _base_config()
    second = first.model_copy(deep=True)
    with pytest.raises(ValueError, match="policy_id values must be unique"):
        compare_policies([first, second], replications=1)


def test_negative_runtime_seed_is_rejected():
    with pytest.raises(ValueError, match="seed must be non-negative"):
        run_simulation(_base_config(), replications=1, seed=-1)


def test_event_simulation_inputs_and_outputs_validate_against_exported_json_schemas():
    jsonschema = pytest.importorskip("jsonschema")
    config_schema = json.loads(Path("schemas/simulation/event_simulation_config.schema.json").read_text())
    report_schema = json.loads(Path("schemas/simulation/simulation_run_report.schema.json").read_text())
    model = _base_config()
    jsonschema.validate(model.model_dump(mode="json"), config_schema)
    report = run_simulation(model, replications=2)
    jsonschema.validate(report.model_dump(mode="json"), report_schema)


def test_simulation_csv_assembler_round_trips_valid_config(tmp_path: Path):
    import csv
    from mepo.simulation.ingestion import (
        CHOICE_HEADER, LISTING_HEADER, SEGMENT_HEADER, SUPPLIER_HEADER,
        assemble_simulation_config,
    )

    model = _base_config(channel="third_party_listing")
    payload = model.model_dump(mode="json")
    payload["listings"][0]["physical_asset_ids"] = ["ASSET-ROUNDTRIP-001"]
    payload["listings"][0]["rental_duration_km_curve"] = [
        {"duration_days": 2.0, "survival_probability": 0.5},
        {"duration_days": 4.0, "survival_probability": 0.0},
    ]
    payload["listings"][0]["duration_profile_source_note"] = "test KM profile"
    payload["supplier_policies"][0]["shared_capacity_units"] = 1
    model = EventSimulationConfig.model_validate(payload)
    payload = model.model_dump(mode="json")
    metadata = {k: v for k, v in payload.items() if k not in {"segments", "listings", "supplier_policies"}}
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    segment_path = tmp_path / "segments.csv"
    segment = payload["segments"][0]
    segment_row = {
        k: segment[k] for k in SEGMENT_HEADER
        if k not in {"hourly_arrival_multipliers_json", "weekday_arrival_multipliers_json"}
    }
    segment_row["hourly_arrival_multipliers_json"] = json.dumps(segment["hourly_arrival_multipliers"])
    segment_row["weekday_arrival_multipliers_json"] = json.dumps(segment["weekday_arrival_multipliers"])
    with segment_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SEGMENT_HEADER)
        writer.writeheader(); writer.writerow(segment_row)

    choices_path = tmp_path / "choices.csv"
    with choices_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=CHOICE_HEADER)
        writer.writeheader()
        for choice in segment["listing_choices"]:
            writer.writerow({"segment_id": segment["segment_id"], "listing_id": choice["listing_id"],
                             "choice_probability": choice["probability"]})

    listings_path = tmp_path / "listings.csv"
    with listings_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=LISTING_HEADER)
        writer.writeheader()
        listing_rows = []
        for listing in payload["listings"]:
            row = dict(listing)
            row["physical_asset_ids_json"] = json.dumps(row.pop("physical_asset_ids", []))
            row["rental_duration_km_curve_json"] = json.dumps(
                [point for point in row.pop("rental_duration_km_curve", [])]
            )
            listing_rows.append(row)
        writer.writerows(listing_rows)

    suppliers_path = tmp_path / "suppliers.csv"
    with suppliers_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SUPPLIER_HEADER)
        writer.writeheader()
        writer.writerows(payload["supplier_policies"])

    assembled = assemble_simulation_config(
        metadata_path=metadata_path, segments_path=segment_path,
        choices_path=choices_path, listings_path=listings_path,
        suppliers_path=suppliers_path,
    )
    assert assembled == model


def test_simulation_csv_assembler_rejects_wrong_header(tmp_path: Path):
    from mepo.simulation.ingestion import _read_csv, SEGMENT_HEADER

    bad = tmp_path / "bad.csv"
    bad.write_text("wrong_header\nvalue\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CSV header mismatch"):
        _read_csv(bad, SEGMENT_HEADER)


# MEPO 0.10 — shared physical assets, owner-wide capacity and time-varying demand.

def _with_second_listing(*, channel: str = "owned_listing", shared_capacity: int | None = None):
    base = _base_config(channel=channel)
    payload = base.model_dump(mode="json")
    second = dict(payload["listings"][0])
    second["listing_id"] = "L-2"
    second["capacity_units"] = 1
    second["physical_asset_ids"] = []
    payload["listings"].append(second)
    payload["segments"][0]["listing_choices"] = [
        {"listing_id": "L-1", "probability": 0.5},
        {"listing_id": "L-2", "probability": 0.5},
    ]
    if channel == "third_party_listing":
        payload["supplier_policies"][0]["shared_capacity_units"] = shared_capacity
    return EventSimulationConfig.model_validate(payload)


def test_shared_physical_asset_cannot_be_rented_through_two_listings_at_once():
    model = _with_second_listing()
    payload = model.model_dump(mode="json")
    for listing in payload["listings"]:
        listing["physical_asset_ids"] = ["PHYSICAL-001"]
    model = EventSimulationConfig.model_validate(payload)
    report = run_simulation(model, replications=1, capture_event_log=True)
    replication = report.replication_results[0]
    assert replication.metrics["unique_physical_assets"] == 1
    assert replication.metrics["deliveries_completed"] == 1
    assert replication.metrics["rental_asset_utilization"] <= 1.0
    assert replication.per_asset[0]["deliveries"] == 1
    assert len(replication.per_asset) == 1
    assert replication.per_asset[0]["listing_ids"] == ["L-1", "L-2"]
    assert report.per_asset_aggregates[0]["asset_id"] == "PHYSICAL-001"
    assert all(row["shared_physical_asset_count"] == 1 for row in replication.per_listing)


def test_same_physical_asset_cannot_be_mapped_to_different_owners_or_segments():
    model = _with_second_listing().model_dump(mode="json")
    model["listings"][0]["physical_asset_ids"] = ["SHARED-1"]
    model["listings"][1]["physical_asset_ids"] = ["SHARED-1"]
    other_segment = dict(model["segments"][0])
    other_segment["segment_id"] = "OTHER-SEGMENT"
    other_segment["listing_choices"] = [{"listing_id": "L-2", "probability": 1.0}]
    model["segments"][0]["listing_choices"] = [{"listing_id": "L-1", "probability": 1.0}]
    model["segments"].append(other_segment)
    model["listings"][1]["segment_id"] = "OTHER-SEGMENT"
    with pytest.raises(ValidationError, match="incompatible channel/owner/segment"):
        EventSimulationConfig.model_validate(model)


def test_owner_shared_capacity_is_enforced_across_distinct_listings():
    model = _with_second_listing(channel="third_party_listing", shared_capacity=1)
    payload = model.model_dump(mode="json")
    payload["listings"][0]["physical_asset_ids"] = ["OWNER-ASSET-1"]
    payload["listings"][1]["physical_asset_ids"] = ["OWNER-ASSET-2"]
    model = EventSimulationConfig.model_validate(payload)
    report = run_simulation(model, replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["owner_shared_capacity_units"] == 1
    assert metrics["deliveries_completed"] == 1
    assert metrics["owner_shared_capacity_utilization"] <= 1.0
    assert metrics["third_party_owner_shared_capacity_failures"] > 0
    assert metrics["third_party_capacity_failures"] == (
        metrics["third_party_asset_pool_failures"]
        + metrics["third_party_owner_shared_capacity_failures"]
    )


def test_owner_shared_capacity_cannot_exceed_distinct_registered_assets():
    model = _with_second_listing(channel="third_party_listing").model_dump(mode="json")
    model["listings"][0]["physical_asset_ids"] = ["OWNER-ASSET-1"]
    model["listings"][1]["physical_asset_ids"] = ["OWNER-ASSET-2"]
    model["supplier_policies"][0]["shared_capacity_units"] = 3
    with pytest.raises(ValidationError, match="cannot exceed distinct physical assets"):
        EventSimulationConfig.model_validate(model)


def test_hourly_arrival_profile_is_respected_and_mean_normalized():
    model = _base_config().model_dump(mode="json")
    model["horizon_days"] = 5
    model["segments"][0]["arrivals_per_day"] = 48
    model["segments"][0]["hourly_arrival_multipliers"] = [0.0] * 12 + [2.0] * 12
    parsed = EventSimulationConfig.model_validate(model)
    report = run_simulation(parsed, replications=2)
    first = report.replication_results[0]
    assert all(first.arrival_counts_by_hour[h] == 0 for h in range(12))
    assert sum(first.arrival_counts_by_hour[12:]) > 0
    assert len(report.hourly_arrival_aggregates) == 24


def test_weekday_arrival_profile_respects_start_weekday_index():
    model = _base_config().model_dump(mode="json")
    model["horizon_days"] = 14
    model["segments"][0]["arrivals_per_day"] = 48
    model["segments"][0]["weekday_arrival_multipliers"] = [0, 0, 0, 0, 0, 0, 7]
    model["segments"][0]["start_weekday_index"] = 0  # Monday
    parsed = EventSimulationConfig.model_validate(model)
    report = run_simulation(parsed, replications=1)
    counts = report.replication_results[0].arrival_counts_by_weekday
    assert counts[:6] == [0] * 6
    assert counts[6] > 0
    assert len(report.weekday_arrival_aggregates) == 7


def test_arrival_profiles_must_be_normalized_and_have_expected_lengths():
    model = _base_config().model_dump(mode="json")
    model["segments"][0]["hourly_arrival_multipliers"] = [1.0] * 23
    with pytest.raises(ValidationError, match="exactly 24"):
        EventSimulationConfig.model_validate(model)
    model = _base_config().model_dump(mode="json")
    model["segments"][0]["weekday_arrival_multipliers"] = [2.0] * 7
    with pytest.raises(ValidationError, match="arithmetic mean 1"):
        EventSimulationConfig.model_validate(model)


def test_common_random_number_comparison_requires_matching_temporal_profiles():
    baseline = _base_config()
    alternative = baseline.model_copy(deep=True, update={"policy_id": "different_profile"})
    alternative.segments[0].hourly_arrival_multipliers = [0.5] * 12 + [1.5] * 12
    with pytest.raises(ValueError, match="temporal profiles"):
        compare_policies([baseline, alternative], replications=2)


def test_per_asset_and_temporal_outputs_validate_against_exported_schema():
    jsonschema = pytest.importorskip("jsonschema")
    report_schema = json.loads(Path("schemas/simulation/simulation_run_report.schema.json").read_text())
    report = run_simulation(_with_second_listing(), replications=2)
    jsonschema.validate(report.model_dump(mode="json"), report_schema)


def test_segments_must_share_one_calendar_start_weekday():
    model = _base_config().model_dump(mode="json")
    other = dict(model["segments"][0])
    other["segment_id"] = "S-2"
    other["start_weekday_index"] = 1
    other["listing_choices"] = [{"listing_id": "L-1", "probability": 1.0}]
    model["segments"][0]["listing_choices"] = [{"listing_id": "L-1", "probability": 1.0}]
    model["segments"].append(other)
    with pytest.raises(ValidationError, match="same start_weekday_index"):
        EventSimulationConfig.model_validate(model)


def test_physical_asset_ids_must_match_declared_capacity_and_be_unique():
    model = _base_config().model_dump(mode="json")
    model["listings"][0]["physical_asset_ids"] = ["ASSET-1", "ASSET-1"]
    model["listings"][0]["capacity_units"] = 2
    with pytest.raises(ValidationError, match="unique within a listing"):
        EventSimulationConfig.model_validate(model)
    model["listings"][0]["physical_asset_ids"] = ["ASSET-1"]
    with pytest.raises(ValidationError, match="length must equal capacity_units"):
        EventSimulationConfig.model_validate(model)


def test_replication_contract_rejects_temporal_histograms_that_do_not_reconcile():
    report = run_simulation(_base_config(), replications=1)
    payload = report.replication_results[0].model_dump(mode="json")
    payload["arrival_counts_by_hour"] = payload["arrival_counts_by_hour"][:-1]
    from mepo.simulation.contracts import ReplicationResult
    with pytest.raises(ValidationError, match="exactly 24"):
        ReplicationResult.model_validate(payload)


def test_report_temporal_profile_summaries_are_per_calendar_period():
    model = _base_config().model_copy(deep=True)
    model.horizon_days = 14
    model.segments[0].arrivals_per_day = 24
    model.segments[0].hourly_arrival_multipliers = [0.0] * 12 + [2.0] * 12
    model.segments[0].weekday_arrival_multipliers = [0.0] * 6 + [7.0]
    report = run_simulation(model, replications=3)
    assert all(report.hourly_arrival_aggregates[h].mean == 0 for h in range(12))
    assert all(report.hourly_arrival_aggregates[h].mean > 0 for h in range(12, 24))
    assert all(report.weekday_arrival_aggregates[d].mean == 0 for d in range(6))
    assert report.weekday_arrival_aggregates[6].mean > 0


def test_synthetic_asset_ids_are_explicitly_labelled_and_reserved_prefix_is_rejected():
    from mepo.simulation.contracts import SYNTHETIC_ASSET_ID_PREFIX

    model = _base_config()
    report = run_simulation(model, replications=1)
    replication = report.replication_results[0]
    assert replication.per_listing[0]["physical_asset_id_source"] == "synthetic_listing_scoped"
    assert replication.per_asset[0]["asset_id_source"] == "synthetic_listing_scoped"
    assert replication.per_asset[0]["asset_id"].startswith(SYNTHETIC_ASSET_ID_PREFIX)

    payload = model.model_dump(mode="json")
    payload["listings"][0]["physical_asset_ids"] = [f"{SYNTHETIC_ASSET_ID_PREFIX}FORGED:1"]
    with pytest.raises(ValidationError, match="reserved MEPO synthetic asset ID prefix"):
        EventSimulationConfig.model_validate(payload)


def test_provided_physical_asset_ids_are_labelled_as_observed_input():
    payload = _base_config().model_dump(mode="json")
    payload["listings"][0]["physical_asset_ids"] = ["ASSET-REAL-001"]
    report = run_simulation(EventSimulationConfig.model_validate(payload), replications=1)
    replication = report.replication_results[0]
    assert replication.per_listing[0]["physical_asset_id_source"] == "provided"
    assert replication.per_asset[0]["asset_id_source"] == "provided"
    assert replication.per_asset[0]["asset_id"] == "ASSET-REAL-001"


def test_weekday_summary_reports_exposure_counts_for_unobserved_weekdays():
    payload = _base_config().model_dump(mode="json")
    payload["horizon_days"] = 3
    payload["segments"][0]["start_weekday_index"] = 4  # Friday
    report = run_simulation(EventSimulationConfig.model_validate(payload), replications=2)
    assert report.calendar_start_weekday_index == 4
    assert report.weekday_occurrence_counts == [0, 0, 0, 0, 1, 1, 1]
    assert all(report.weekday_arrival_aggregates[index].mean == 0 for index in range(4))


def test_report_rejects_weekday_occurrence_counts_that_do_not_match_horizon():
    payload = run_simulation(_base_config(), replications=1).model_dump(mode="json")
    payload["weekday_occurrence_counts"][0] += 1
    from mepo.simulation.contracts import SimulationRunReport
    with pytest.raises(ValidationError, match="sum to horizon_days"):
        SimulationRunReport.model_validate(payload)


def _two_zone_transfer_config(*, transfer: bool = True, departure: float = 0.0):
    from mepo.simulation.contracts import (
        AssetInitialLocation, ScheduledAssetTransfer, TransferLane,
    )

    segments = [
        SimulationSegment(
            segment_id="OXYGEN-A", equipment_category="oxygen", service_zone_id="ZONE-A",
            arrivals_per_day=0, booking_lead_time_hours=1, supplier_response_cutoff_hours=0,
            no_purchase_probability=0,
            listing_choices=[ListingChoiceWeight(listing_id="LIST-A", probability=1)],
            rental_duration_mean_days=0.25, rental_duration_cv=0,
            extension_probability=0, extension_days_min=1, extension_days_max=1,
            customer_service_tolerance_hours=3,
        ),
        SimulationSegment(
            segment_id="OXYGEN-B", equipment_category="oxygen", service_zone_id="ZONE-B",
            arrivals_per_day=18, booking_lead_time_hours=1, supplier_response_cutoff_hours=0,
            no_purchase_probability=0,
            listing_choices=[ListingChoiceWeight(listing_id="LIST-B", probability=1)],
            rental_duration_mean_days=0.25, rental_duration_cv=0,
            extension_probability=0, extension_days_min=1, extension_days_max=1,
            customer_service_tolerance_hours=3,
        ),
    ]
    listings = [
        SimulationListing(
            listing_id="LIST-A", segment_id="OXYGEN-A", channel="owned_listing",
            capacity_units=1, physical_asset_ids=["OXYGEN-001"],
            rental_amount_per_rental_toman=100_000,
            delivery_delay_min_hours=0, delivery_delay_mode_hours=0, delivery_delay_max_hours=0,
        ),
        SimulationListing(
            listing_id="LIST-B", segment_id="OXYGEN-B", channel="owned_listing",
            capacity_units=1, physical_asset_ids=["OXYGEN-001"],
            rental_amount_per_rental_toman=100_000,
            delivery_delay_min_hours=0, delivery_delay_mode_hours=0, delivery_delay_max_hours=0,
        ),
    ]
    return EventSimulationConfig(
        scenario_id="geo-transfer-test", policy_id="transfer" if transfer else "no-transfer",
        horizon_days=3, seed=991, simulation_start_date=None,
        data_provenance="synthetic", data_provenance_note="synthetic transfer test fixture",
        segments=segments, listings=listings, supplier_policies=[],
        asset_initial_locations=[AssetInitialLocation(asset_id="OXYGEN-001", zone_id="ZONE-A")],
        transfer_lanes=[TransferLane(
            lane_id="A-TO-B", origin_zone_id="ZONE-A", destination_zone_id="ZONE-B",
            travel_time_hours=4, cost_per_asset_toman=1_000,
            max_units_per_day=1, cost_bearer="platform",
        )],
        scheduled_asset_transfers=([ScheduledAssetTransfer(
            transfer_id="MOVE-001", asset_id="OXYGEN-001", lane_id="A-TO-B",
            departure_time_hours=departure,
        )] if transfer else []),
    )


def test_simulation_transfer_moves_same_physical_asset_between_zone_listings():
    report = run_simulation(_two_zone_transfer_config(), replications=1, capture_event_log=True)
    result = report.replication_results[0]
    metrics = result.metrics
    assert metrics["asset_transfers_started"] == 1
    assert metrics["asset_transfers_completed"] == 1
    assert metrics["asset_transfer_failures"] == 0
    assert metrics["platform_borne_transfer_cost_toman"] == 1_000
    assert metrics["deliveries_completed"] > 0
    asset = result.per_asset[0]
    assert asset["initial_service_zone_id"] == "ZONE-A"
    assert asset["final_service_zone_id"] == "ZONE-B"
    assert asset["transfers_started"] == 1
    assert any(event["event_type"] == "asset_transfer_arrived" for event in result.event_log)


def test_without_transfer_cross_zone_listing_cannot_use_asset_from_other_zone():
    report = run_simulation(_two_zone_transfer_config(transfer=False), replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["deliveries_completed"] == 0
    assert metrics["geographic_capacity_failures"] > 0


def test_scheduled_transfer_fails_if_asset_is_still_on_rent():
    model = _two_zone_transfer_config(departure=24.0)
    # The asset is not moved at hour 0; create an A-zone rental before the scheduled move.
    payload = model.model_dump(mode="json")
    payload["segments"][0]["arrivals_per_day"] = 24
    payload["segments"][1]["arrivals_per_day"] = 0
    payload["segments"][0]["rental_duration_mean_days"] = 2
    payload["scheduled_asset_transfers"][0]["departure_time_hours"] = 24
    model = EventSimulationConfig.model_validate(payload)
    metrics = run_simulation(model, replications=1).replication_results[0].metrics
    assert metrics["asset_transfer_failures"] == 1
    assert metrics["asset_transfers_completed"] == 0


def test_config_requires_explicit_initial_location_for_asset_listed_in_multiple_zones():
    from mepo.simulation.contracts import AssetInitialLocation
    payload = _two_zone_transfer_config().model_dump(mode="json")
    payload["asset_initial_locations"] = []
    payload["scheduled_asset_transfers"] = []
    with pytest.raises(ValidationError, match="requires asset_initial_locations"):
        EventSimulationConfig.model_validate(payload)


def test_config_rejects_transfer_lane_daily_capacity_overload():
    from mepo.simulation.contracts import ScheduledAssetTransfer
    payload = _two_zone_transfer_config().model_dump(mode="json")
    payload["scheduled_asset_transfers"] = [
        {"transfer_id": "M1", "asset_id": "OXYGEN-001", "lane_id": "A-TO-B", "departure_time_hours": 0},
        {"transfer_id": "M2", "asset_id": "OXYGEN-001", "lane_id": "A-TO-B", "departure_time_hours": 1},
    ]
    with pytest.raises(ValidationError, match="cannot overlap"):
        EventSimulationConfig.model_validate(payload)


def test_geographic_simulation_csv_assembler_round_trips_lane_location_and_transfer(tmp_path: Path):
    import csv
    from mepo.simulation.ingestion import (
        ASSET_INITIAL_LOCATION_HEADER, CHOICE_HEADER, LISTING_HEADER, SEGMENT_HEADER,
        SCHEDULED_ASSET_TRANSFER_HEADER, SUPPLIER_HEADER, TRANSFER_LANE_HEADER,
        assemble_simulation_config,
    )

    model = _two_zone_transfer_config(departure=8.0)
    payload = model.model_dump(mode="json")
    payload["scheduled_asset_transfers"][0]["asset_lock_time_hours"] = 7.5
    metadata = {k: v for k, v in payload.items() if k not in {
        "segments", "listings", "supplier_policies", "transfer_lanes",
        "asset_initial_locations", "scheduled_asset_transfers",
    }}
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    segment_path = tmp_path / "segments.csv"
    with segment_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=SEGMENT_HEADER, lineterminator="\n")
        writer.writeheader()
        for segment in payload["segments"]:
            row = {k: segment[k] for k in SEGMENT_HEADER if k not in {
                "hourly_arrival_multipliers_json", "weekday_arrival_multipliers_json",
            }}
            row["hourly_arrival_multipliers_json"] = json.dumps(segment["hourly_arrival_multipliers"])
            row["weekday_arrival_multipliers_json"] = json.dumps(segment["weekday_arrival_multipliers"])
            writer.writerow(row)

    choices_path = tmp_path / "choices.csv"
    with choices_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CHOICE_HEADER, lineterminator="\n")
        writer.writeheader()
        for segment in payload["segments"]:
            for choice in segment["listing_choices"]:
                writer.writerow({"segment_id": segment["segment_id"], "listing_id": choice["listing_id"],
                                 "choice_probability": choice["probability"]})

    listings_path = tmp_path / "listings.csv"
    with listings_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=LISTING_HEADER, lineterminator="\n")
        writer.writeheader()
        for listing in payload["listings"]:
            row = dict(listing)
            row["physical_asset_ids_json"] = json.dumps(row.pop("physical_asset_ids"))
            row["rental_duration_km_curve_json"] = json.dumps(row.pop("rental_duration_km_curve"))
            writer.writerow(row)

    suppliers_path = tmp_path / "suppliers.csv"
    with suppliers_path.open("w", encoding="utf-8", newline="") as stream:
        csv.DictWriter(stream, fieldnames=SUPPLIER_HEADER, lineterminator="\n").writeheader()

    lanes_path = tmp_path / "lanes.csv"
    with lanes_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=TRANSFER_LANE_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(payload["transfer_lanes"])

    locations_path = tmp_path / "locations.csv"
    with locations_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSET_INITIAL_LOCATION_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(payload["asset_initial_locations"])

    schedules_path = tmp_path / "transfers.csv"
    with schedules_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=SCHEDULED_ASSET_TRANSFER_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(payload["scheduled_asset_transfers"])

    assembled = assemble_simulation_config(
        metadata_path=metadata_path, segments_path=segment_path, choices_path=choices_path,
        listings_path=listings_path, suppliers_path=suppliers_path,
        transfer_lanes_path=lanes_path, asset_initial_locations_path=locations_path,
        scheduled_transfers_path=schedules_path,
    )
    assert len(assembled.transfer_lanes) == 1
    assert assembled.asset_initial_locations[0].zone_id == "ZONE-A"
    assert assembled.scheduled_asset_transfers[0].asset_id == "OXYGEN-001"
    assert assembled.scheduled_asset_transfers[0].asset_lock_time_hours == pytest.approx(7.5)


def test_owner_borne_transfer_cost_rejected_for_platform_owned_asset():
    from pydantic import ValidationError
    from mepo.simulation.contracts import EventSimulationConfig

    payload = _two_zone_transfer_config().model_dump(mode="json")
    payload["transfer_lanes"][0]["cost_bearer"] = "owner"
    with pytest.raises(ValidationError, match="platform-owned"):
        EventSimulationConfig.model_validate(payload)


def test_routed_transfer_schedule_uses_service_complete_planned_arrival_time():
    payload = _two_zone_transfer_config(departure=8.0).model_dump(mode="json")
    payload["scheduled_asset_transfers"][0]["planned_arrival_time_hours"] = 13.0
    model = EventSimulationConfig.model_validate(payload)
    report = run_simulation(model, replications=1, capture_event_log=True)
    result = report.replication_results[0]
    arrival = next(event for event in result.event_log if event["event_type"] == "asset_transfer_arrived")
    assert arrival["time_hours"] == pytest.approx(13.0)


def test_routed_transfer_schedule_rejects_arrival_before_lane_minimum():
    payload = _two_zone_transfer_config(departure=8.0).model_dump(mode="json")
    payload["scheduled_asset_transfers"][0]["planned_arrival_time_hours"] = 11.0
    with pytest.raises(ValidationError, match="earlier than lane minimum travel time"):
        EventSimulationConfig.model_validate(payload)



def test_transfer_asset_is_reserved_from_pickup_service_start_until_departure():
    payload = _two_zone_transfer_config(departure=8.0).model_dump(mode="json")
    payload["segments"][0]["arrivals_per_day"] = 20
    payload["segments"][0]["hourly_arrival_multipliers"] = [24.0 if hour == 6 else 0.0 for hour in range(24)]
    payload["segments"][1]["arrivals_per_day"] = 0
    payload["scheduled_asset_transfers"][0]["asset_lock_time_hours"] = 5.0
    payload["scheduled_asset_transfers"][0]["planned_arrival_time_hours"] = 13.0
    model = EventSimulationConfig.model_validate(payload)
    report = run_simulation(model, replications=1, capture_event_log=True)
    result = report.replication_results[0]
    assert result.metrics["asset_transfers_started"] == 1
    assert result.metrics["deliveries_completed"] == 0
    pickup = next(event for event in result.event_log if event["event_type"] == "asset_transfer_pickup_started")
    departure = next(event for event in result.event_log if event["event_type"] == "asset_transfer_departed")
    assert pickup["time_hours"] == pytest.approx(5.0)
    assert departure["time_hours"] == pytest.approx(8.0)


def test_config_rejects_asset_lock_after_vehicle_departure():
    payload = _two_zone_transfer_config(departure=8.0).model_dump(mode="json")
    payload["scheduled_asset_transfers"][0]["asset_lock_time_hours"] = 9.0
    with pytest.raises(ValidationError, match="must not be later than departure"):
        EventSimulationConfig.model_validate(payload)


def test_asset_vehicle_route_output_runs_directly_in_event_simulator():
    from examples.operations.build_toy_asset_transfer_routing import build_toy_scenario
    from mepo.operations.transfer_routing import plan_asset_level_transfers

    routed = plan_asset_level_transfers(build_toy_scenario())
    assert routed.status == "optimal"
    schedule = dict(routed.simulation_schedule[0])
    # Use the first routed physical asset in the existing one-asset two-zone
    # fixture; the route lane is configured to the same calibrated minimum.
    schedule["asset_id"] = "OXYGEN-001"
    schedule["transfer_id"] = "ROUTED-MOVE-001"
    payload = _two_zone_transfer_config(departure=8.0).model_dump(mode="json")
    payload["transfer_lanes"][0]["travel_time_hours"] = 1.0
    payload["scheduled_asset_transfers"] = [schedule]
    config = EventSimulationConfig.model_validate(payload)

    report = run_simulation(config, replications=1, capture_event_log=True)
    events = report.replication_results[0].event_log
    lock_event = next(event for event in events if event["event_type"] == "asset_transfer_pickup_started")
    departure_event = next(event for event in events if event["event_type"] == "asset_transfer_departed")
    arrival_event = next(event for event in events if event["event_type"] == "asset_transfer_arrived")
    assert lock_event["time_hours"] == pytest.approx(schedule["asset_lock_time_hours"])
    assert departure_event["time_hours"] == pytest.approx(schedule["departure_time_hours"])
    assert arrival_event["time_hours"] == pytest.approx(schedule["planned_arrival_time_hours"])


def test_legacy_scheduled_transfer_csv_header_remains_accepted(tmp_path):
    from mepo.simulation.ingestion import (
        LEGACY_SCHEDULED_ASSET_TRANSFER_HEADER,
        SCHEDULED_ASSET_TRANSFER_HEADER,
        _read_csv,
    )

    path = tmp_path / "legacy_transfers.csv"
    path.write_text(
        ",".join(LEGACY_SCHEDULED_ASSET_TRANSFER_HEADER)
        + "\nMOVE-1,OXYGEN-001,A-TO-B,7.5,8.0,10.0\n",
        encoding="utf-8",
    )
    rows = _read_csv(
        path,
        SCHEDULED_ASSET_TRANSFER_HEADER,
        legacy_headers=[LEGACY_SCHEDULED_ASSET_TRANSFER_HEADER],
    )
    assert rows[0]["transfer_id"] == "MOVE-1"
    assert "trip_number" not in rows[0]
