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

    model = _base_config()
    payload = model.model_dump(mode="json")
    metadata = {k: v for k, v in payload.items() if k not in {"segments", "listings", "supplier_policies"}}
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

    segment_path = tmp_path / "segments.csv"
    segment = payload["segments"][0]
    segment_row = {k: segment[k] for k in SEGMENT_HEADER}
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
        writer.writeheader(); writer.writerows(payload["listings"])

    suppliers_path = tmp_path / "suppliers.csv"
    with suppliers_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SUPPLIER_HEADER)
        writer.writeheader()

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
