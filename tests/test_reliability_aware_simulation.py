from __future__ import annotations

import pytest
from pydantic import ValidationError

from mepo.simulation.contracts import (
    AssetReliabilityPolicy,
    EventSimulationConfig,
    ListingChoiceWeight,
    SimulationListing,
    SimulationSegment,
    SupplierReliabilityPolicy,
)
from mepo.simulation.engine import run_simulation


def _scenario(*, channel: str = "owned_listing", policy: bool = True,
              repair_hours: float = 10.0, cost_bearer: str = "platform",
              failure_rate: float = 1000.0) -> EventSimulationConfig:
    owner_id = "OWNER-1" if channel == "third_party_listing" else None
    listing = SimulationListing(
        listing_id="L-1", segment_id="S-1", channel=channel,
        owner_id=owner_id, capacity_units=1, physical_asset_ids=["ASSET-1"],
        rental_amount_per_rental_toman=100_000,
        delivery_fee_collected_toman=10_000,
        logistics_cost_per_rental_toman=5_000,
        platform_service_cost_per_rental_toman=2_000,
        expected_risk_cost_per_rental_toman=1_000,
        commission_rate=0.2 if channel == "third_party_listing" else 0.0,
        cleaning_hours=1.0,
    )
    supplier_policies = []
    if channel == "third_party_listing":
        supplier_policies = [SupplierReliabilityPolicy(
            owner_id="OWNER-1", response_probability=1.0,
            response_latency_min_hours=0.0, response_latency_mode_hours=0.0,
            response_latency_max_hours=0.0,
            acceptance_probability_given_response=1.0,
            fulfilment_probability_given_acceptance=1.0,
            delivery_delay_min_hours=0.0, delivery_delay_mode_hours=0.0,
            delivery_delay_max_hours=0.0,
        )]
    reliability_policies = []
    if policy:
        reliability_policies = [AssetReliabilityPolicy(
            asset_id="ASSET-1", channel=channel, owner_id=owner_id,
            failure_rate_per_1000_operating_hours=failure_rate,
            repair_response_delay_min_hours=0.0,
            repair_response_delay_mode_hours=0.0,
            repair_response_delay_max_hours=0.0,
            repair_duration_min_hours=repair_hours,
            repair_duration_mode_hours=repair_hours,
            repair_duration_max_hours=repair_hours,
            post_repair_check_hours=0.0,
            repair_cost_per_failure_toman=50_000,
            cost_bearer=cost_bearer,
            policy_basis="synthetic_fixture",
            source_note="Deterministic software fixture; not observed reliability evidence.",
        )]
    return EventSimulationConfig(
        scenario_id="reliability-test", policy_id="test-policy",
        horizon_days=3, seed=7, annual_discount_rate=0.0,
        data_provenance="synthetic", data_provenance_note="synthetic test fixture",
        segments=[SimulationSegment(
            segment_id="S-1", equipment_category="oxygen_concentrator",
            service_zone_id="ZONE-1", arrivals_per_day=8.0,
            booking_lead_time_hours=0.1, supplier_response_cutoff_hours=0.01,
            no_purchase_probability=0.0,
            listing_choices=[ListingChoiceWeight(listing_id="L-1", probability=1.0)],
            customer_cancel_probability=0.0,
            rental_duration_mean_days=0.1, rental_duration_cv=0.0,
            extension_probability=0.0, extension_days_min=1, extension_days_max=1,
        )],
        listings=[listing], supplier_policies=supplier_policies,
        asset_reliability_policies=reliability_policies,
    )


def test_reliability_policy_generates_recurrent_failures_and_repairs_during_rental():
    model = _scenario()
    report = run_simulation(model, replications=1, capture_event_log=True)
    replication = report.replication_results[0]
    metrics = replication.metrics

    assert metrics["asset_failure_events"] > 0
    assert metrics["asset_repairs_completed"] == metrics["asset_failure_events"]
    assert metrics["asset_repair_downtime_hours"] == pytest.approx(
        metrics["asset_failure_events"] * 10.0
    )
    assert metrics["rental_service_interruption_hours"] > 0
    assert metrics["platform_borne_asset_repair_cost_toman"] == pytest.approx(
        metrics["asset_failure_events"] * 50_000
    )
    assert metrics["platform_contribution_after_platform_repair_cost_toman"] < metrics["platform_contribution_toman"]
    assert replication.per_asset[0]["failure_events"] == metrics["asset_failure_events"]
    assert replication.per_asset[0]["reliability_policy_configured"] is True

    failure_events = [x for x in replication.event_log if x["event_type"] == "asset_failure"]
    repair_events = [x for x in replication.event_log if x["event_type"] == "asset_repair_complete"]
    assert failure_events and repair_events
    assert all(x["asset_id"] == "ASSET-1" and x["listing_id"] == "L-1" for x in failure_events)
    assert all(x["asset_id"] == "ASSET-1" for x in repair_events)


def test_repair_after_rental_return_extends_asset_unavailability_and_reduces_later_deliveries():
    model = _scenario()
    with_reliability = run_simulation(model, replications=1, capture_event_log=True)
    without_reliability = run_simulation(_scenario(policy=False), replications=1)
    observed = with_reliability.replication_results[0]
    baseline = without_reliability.replication_results[0]

    assert observed.metrics["deliveries_completed"] < baseline.metrics["deliveries_completed"]
    events = observed.event_log
    first_return = next(x for x in events if x["event_type"] == "rental_return")
    first_failure = next(x for x in events if x["event_type"] == "asset_failure")
    first_repair = next(x for x in events if x["event_type"] == "asset_repair_complete")
    later_deliveries = [
        x for x in events
        if x["event_type"] == "rental_delivered" and x["time_hours"] > first_return["time_hours"]
    ]
    assert first_failure["time_hours"] < first_return["time_hours"] < first_repair["time_hours"]
    assert later_deliveries
    assert later_deliveries[0]["time_hours"] >= first_repair["time_hours"]


def test_missing_reliability_policy_means_no_simulated_failure_not_zero_reliability_estimate():
    report = run_simulation(_scenario(policy=False), replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["asset_failure_events"] == 0
    assert metrics["asset_repair_cost_toman"] == 0
    assert metrics["assets_without_reliability_policy"] == 1
    assert report.replication_results[0].per_asset[0]["reliability_policy_configured"] is False


def test_zero_failure_rate_policy_is_an_explicit_no_failure_assumption():
    report = run_simulation(_scenario(failure_rate=0.0), replications=1)
    metrics = report.replication_results[0].metrics
    assert metrics["asset_failure_events"] == 0
    assert metrics["assets_with_reliability_policy"] == 1
    assert metrics["assets_without_reliability_policy"] == 0


def test_repair_ongoing_at_horizon_is_reported_as_censored_not_completed():
    report = run_simulation(_scenario(repair_hours=1_000.0), replications=1)
    replication = report.replication_results[0]
    assert replication.metrics["asset_failure_events"] > 0
    assert replication.metrics["asset_repairs_ongoing_at_horizon"] == 1
    assert replication.metrics["asset_repairs_completed"] == 0
    assert replication.per_asset[0]["repairs_ongoing_at_horizon"] == 1


def test_third_party_repair_cost_can_be_owner_borne_and_is_not_charged_to_platform():
    report = run_simulation(
        _scenario(channel="third_party_listing", cost_bearer="owner"),
        replications=1,
    )
    metrics = report.replication_results[0].metrics
    assert metrics["third_party_asset_failure_events"] > 0
    assert metrics["owned_asset_failure_events"] == 0
    assert metrics["owner_borne_asset_repair_cost_toman"] > 0
    assert metrics["platform_borne_asset_repair_cost_toman"] == 0
    assert metrics["platform_contribution_after_platform_repair_cost_toman"] == pytest.approx(
        metrics["platform_contribution_toman"]
    )


def test_failure_stream_is_reproducible_and_does_not_change_arrival_random_stream():
    with_policy = _scenario()
    without_policy = _scenario(policy=False)
    first = run_simulation(with_policy, replications=2)
    second = run_simulation(with_policy, replications=2)
    baseline = run_simulation(without_policy, replications=2)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    for observed, control in zip(first.replication_results, baseline.replication_results):
        assert observed.metrics["requests_generated"] == control.metrics["requests_generated"]
        assert observed.seed == control.seed


def test_config_rejects_unknown_asset_or_mismatched_asset_ownership():
    payload = _scenario().model_dump(mode="json")
    payload["asset_reliability_policies"][0]["asset_id"] = "NOT-REGISTERED"
    with pytest.raises(ValidationError, match="unknown physical asset"):
        EventSimulationConfig.model_validate(payload)

    payload = _scenario().model_dump(mode="json")
    payload["asset_reliability_policies"][0]["channel"] = "third_party_listing"
    payload["asset_reliability_policies"][0]["owner_id"] = "OTHER-OWNER"
    with pytest.raises(ValidationError, match="does not match physical asset"):
        EventSimulationConfig.model_validate(payload)


def test_config_rejects_invalid_policy_basis_and_owner_cost_for_owned_asset():
    payload = _scenario().model_dump(mode="json")
    payload["asset_reliability_policies"][0]["policy_basis"] = "observed_estimate"
    with pytest.raises(ValidationError, match="wholly synthetic"):
        EventSimulationConfig.model_validate(payload)

    payload = _scenario().model_dump(mode="json")
    payload["asset_reliability_policies"][0]["cost_bearer"] = "owner"
    with pytest.raises(ValidationError, match="only valid for third-party"):
        EventSimulationConfig.model_validate(payload)


def test_positive_failure_rate_requires_positive_repair_duration():
    payload = _scenario().model_dump(mode="json")["asset_reliability_policies"][0]
    payload.update({
        "repair_duration_min_hours": 0,
        "repair_duration_mode_hours": 0,
        "repair_duration_max_hours": 0,
    })
    with pytest.raises(ValidationError, match="positive maximum repair duration"):
        AssetReliabilityPolicy.model_validate(payload)


def test_reliability_policy_csv_assembler_round_trips_config(tmp_path):
    import csv
    import json

    from mepo.simulation.ingestion import (
        ASSET_RELIABILITY_POLICY_HEADER, CHOICE_HEADER, LISTING_HEADER,
        SEGMENT_HEADER, SUPPLIER_HEADER, assemble_simulation_config,
    )

    model = _scenario()
    payload = model.model_dump(mode="json")
    metadata = {
        key: value for key, value in payload.items()
        if key not in {"segments", "listings", "supplier_policies", "asset_reliability_policies"}
    }
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    segment_path = tmp_path / "segments.csv"
    segment = payload["segments"][0]
    segment_row = {
        key: segment[key] for key in SEGMENT_HEADER
        if key not in {"hourly_arrival_multipliers_json", "weekday_arrival_multipliers_json"}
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
        row = dict(payload["listings"][0])
        row["physical_asset_ids_json"] = json.dumps(row.pop("physical_asset_ids"))
        row["rental_duration_km_curve_json"] = json.dumps(row.pop("rental_duration_km_curve"))
        writer.writerow(row)

    suppliers_path = tmp_path / "suppliers.csv"
    with suppliers_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SUPPLIER_HEADER)
        writer.writeheader()

    reliability_path = tmp_path / "asset-reliability.csv"
    with reliability_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=ASSET_RELIABILITY_POLICY_HEADER)
        writer.writeheader()
        writer.writerows(payload["asset_reliability_policies"])

    assembled = assemble_simulation_config(
        metadata_path=metadata_path, segments_path=segment_path,
        choices_path=choices_path, listings_path=listings_path,
        suppliers_path=suppliers_path,
        asset_reliability_policies_path=reliability_path,
    )
    assert assembled.asset_reliability_policies == model.asset_reliability_policies
    assert assembled == model

    # The estimator adapter emits JSON; the public assembler must accept it directly.
    reliability_json_path = tmp_path / "asset-reliability.json"
    reliability_json_path.write_text(json.dumps(payload["asset_reliability_policies"]), encoding="utf-8")
    assembled_json = assemble_simulation_config(
        metadata_path=metadata_path, segments_path=segment_path,
        choices_path=choices_path, listings_path=listings_path,
        suppliers_path=suppliers_path,
        asset_reliability_policies_path=reliability_json_path,
    )
    assert assembled_json == model


def test_reliability_policy_csv_is_optional_for_legacy_scenarios(tmp_path):
    import csv
    import json

    from mepo.simulation.ingestion import (
        CHOICE_HEADER, LISTING_HEADER, SEGMENT_HEADER, SUPPLIER_HEADER,
        assemble_simulation_config,
    )

    model = _scenario(policy=False)
    payload = model.model_dump(mode="json")
    metadata = {
        key: value for key, value in payload.items()
        if key not in {"segments", "listings", "supplier_policies", "asset_reliability_policies"}
    }
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    segment = payload["segments"][0]
    segment_path = tmp_path / "segments.csv"
    row = {key: segment[key] for key in SEGMENT_HEADER
           if key not in {"hourly_arrival_multipliers_json", "weekday_arrival_multipliers_json"}}
    row["hourly_arrival_multipliers_json"] = json.dumps(segment["hourly_arrival_multipliers"])
    row["weekday_arrival_multipliers_json"] = json.dumps(segment["weekday_arrival_multipliers"])
    with segment_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SEGMENT_HEADER); writer.writeheader(); writer.writerow(row)
    choices_path = tmp_path / "choices.csv"
    with choices_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=CHOICE_HEADER); writer.writeheader()
        writer.writerow({"segment_id": "S-1", "listing_id": "L-1", "choice_probability": 1})
    listings_path = tmp_path / "listings.csv"
    with listings_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=LISTING_HEADER); writer.writeheader()
        listing = dict(payload["listings"][0])
        listing["physical_asset_ids_json"] = json.dumps(listing.pop("physical_asset_ids"))
        listing["rental_duration_km_curve_json"] = json.dumps(listing.pop("rental_duration_km_curve"))
        writer.writerow(listing)
    suppliers_path = tmp_path / "suppliers.csv"
    with suppliers_path.open("w", newline="", encoding="utf-8") as stream:
        csv.DictWriter(stream, fieldnames=SUPPLIER_HEADER).writeheader()
    assembled = assemble_simulation_config(
        metadata_path=metadata_path, segments_path=segment_path, choices_path=choices_path,
        listings_path=listings_path, suppliers_path=suppliers_path,
    )
    assert assembled.asset_reliability_policies == []


def test_third_party_capacity_utilization_is_capped_by_the_simulation_horizon_when_repair_is_censored():
    report = run_simulation(
        _scenario(channel="third_party_listing", cost_bearer="owner", repair_hours=1_000.0),
        replications=1,
    )
    metrics = report.replication_results[0].metrics
    assert metrics["asset_repairs_ongoing_at_horizon"] == 1
    assert metrics["owner_shared_capacity_utilization"] <= 1.0
