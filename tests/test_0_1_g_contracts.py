"""Adversarial boundary-contract tests for MEPO 0.1-G."""
from copy import deepcopy
from pathlib import Path
import csv
import json
import math

import pytest
from pydantic import ValidationError

from mepo.core.booking import evaluate_booking_request
from mepo.economics.finance import calculate_transaction_economics
from mepo.economics.pricing import quote_listing, validate_owned_rate_card
from mepo.operations.routing import solve_vrptw
from mepo.operations.task_generation import generate_daily_tasks
from mepo.schemas import (
    BookingCalendarRecord,
    RouteTaskInput,
    VehicleInput,
    validate_scenario_config,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"


def _csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _minimal_route_instance():
    tasks = [
        {"task_id": "P", "task_type": "supplier_pickup", "x_km": 1, "y_km": 0,
         "service_min": 5, "earliest_min": 480, "latest_min": 900,
         "load_units": 1, "load_delta": 1, "pair_id": "A", "pair_role": "pickup"},
        {"task_id": "D", "task_type": "customer_delivery", "x_km": 2, "y_km": 0,
         "service_min": 5, "earliest_min": 480, "latest_min": 900,
         "load_units": 1, "load_delta": -1, "pair_id": "A", "pair_role": "delivery"},
    ]
    vehicles = [{"vehicle_id": "V1", "capacity_units": 1, "shift_start_min": 480,
                 "shift_end_min": 1000, "fixed_activation_cost_toman": 10,
                 "cost_per_km_toman": 2, "driver_cost_per_hour_toman": 3}]
    return tasks, vehicles, {"location_id": "DEPOT", "x_km": 0, "y_km": 0}, {
        "logistics": {"average_vehicle_speed_kmh": 30}
    }


def test_route_task_contract_rejects_nonfinite_and_negative_service():
    base = _minimal_route_instance()[0][0]
    for bad in (float("nan"), float("inf"), float("-inf"), -1):
        data = {**base, "service_min": bad}
        with pytest.raises(ValidationError):
            RouteTaskInput.model_validate(data)


def test_route_task_contract_rejects_invalid_time_windows_and_load_semantics():
    base = _minimal_route_instance()[0][0]
    with pytest.raises(ValidationError, match="latest_min"):
        RouteTaskInput.model_validate({**base, "earliest_min": 700, "latest_min": 600})
    with pytest.raises(ValidationError, match="load_delta"):
        RouteTaskInput.model_validate({**base, "load_delta": -1})
    with pytest.raises(ValidationError, match="load_units"):
        RouteTaskInput.model_validate({**base, "load_units": float("nan")})


@pytest.mark.parametrize("field", [
    "fixed_activation_cost_toman", "cost_per_km_toman", "driver_cost_per_hour_toman"
])
def test_vehicle_contract_rejects_negative_or_nonfinite_costs(field):
    vehicle = _minimal_route_instance()[1][0]
    for bad in (-1, float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValidationError):
            VehicleInput.model_validate({**vehicle, field: bad})


def test_routing_rejects_invalid_time_and_cost_inputs_before_solving():
    tasks, vehicles, depot, config = _minimal_route_instance()
    with pytest.raises(ValidationError):
        solve_vrptw([{**tasks[0], "service_min": -60}, tasks[1]], vehicles, depot, config)
    with pytest.raises(ValidationError):
        solve_vrptw(tasks, [{**vehicles[0], "cost_per_km_toman": -1}], depot, config)
    with pytest.raises(ValueError, match="speed"):
        solve_vrptw(tasks, vehicles, depot, {"logistics": {"average_vehicle_speed_kmh": 0}})
    with pytest.raises(ValueError, match="time_limit_seconds"):
        solve_vrptw(tasks, vehicles, depot, config, time_limit_seconds=float("inf"))


def test_routing_output_has_mandatory_scope_and_assumptions():
    tasks, vehicles, depot, config = _minimal_route_instance()
    result = solve_vrptw(tasks, vehicles, depot, config)
    assert result.run_metadata["optimality_scope"] == "set_partitioning_over_dp_generated_route_columns"
    assert result.run_metadata["assumptions"]
    assert result.run_metadata["limitations"]
    assert result.diagnostics["route_columns_generated"] > 0


def test_finance_rejects_nonfinite_and_negative_values():
    for bad in (float("nan"), float("inf"), float("-inf"), -1):
        with pytest.raises(ValidationError):
            calculate_transaction_economics("third_party", 1000, 0.15,
                                             delivery_fee_collected_toman=0, delivery_cost_toman=bad,
                                             payment_cost_toman=0, support_cost_toman=0,
                                             maintenance_cost_toman=0, capital_cost_toman=0,
                                             expected_risk_cost_toman=0, refundable_deposit_toman=0)
    with pytest.raises(ValidationError):
        calculate_transaction_economics("owned", float("nan"), 0.15,
            delivery_fee_collected_toman=0, delivery_cost_toman=0, payment_cost_toman=0,
            support_cost_toman=0, maintenance_cost_toman=0, capital_cost_toman=0,
            expected_risk_cost_toman=0, refundable_deposit_toman=0)
    with pytest.raises(ValidationError):
        calculate_transaction_economics("owned", 1000, float("nan"),
            delivery_fee_collected_toman=0, delivery_cost_toman=0, payment_cost_toman=0,
            support_cost_toman=0, maintenance_cost_toman=0, capital_cost_toman=0,
            expected_risk_cost_toman=0, refundable_deposit_toman=0)


def test_delivery_fee_treatment_changes_financial_classification_not_hidden_label():
    gross = calculate_transaction_economics(
        "third_party", 1000, 0.15, delivery_fee_collected_toman=100,
        delivery_cost_toman=80, payment_cost_toman=0, support_cost_toman=0,
        maintenance_cost_toman=0, capital_cost_toman=0, expected_risk_cost_toman=0,
        refundable_deposit_toman=0,
        financial_policy={"delivery_fee_treatment": "gross_principal"},
    )
    net = calculate_transaction_economics(
        "third_party", 1000, 0.15, delivery_fee_collected_toman=100,
        delivery_cost_toman=80, payment_cost_toman=0, support_cost_toman=0,
        maintenance_cost_toman=0, capital_cost_toman=0, expected_risk_cost_toman=0,
        refundable_deposit_toman=0,
        financial_policy={"delivery_fee_treatment": "net_pass_through"},
    )
    assert gross["platform_revenue_toman"] == 250
    assert gross["platform_contribution_toman"] == 250 - 80
    assert net["platform_revenue_toman"] == 150
    assert net["platform_contribution_toman"] == 150
    assert net["delivery_fee_net_pass_through_variance_toman"] == 20
    with pytest.raises(ValidationError):
        calculate_transaction_economics(
            "third_party", 1000, 0.15, delivery_fee_collected_toman=0, delivery_cost_toman=0,
            payment_cost_toman=0, support_cost_toman=0, maintenance_cost_toman=0,
            capital_cost_toman=0, expected_risk_cost_toman=0, refundable_deposit_toman=0,
            financial_policy={"delivery_fee_treatment": "some_unimplemented_mode"},
        )


def test_pricing_rejects_nonfinite_rate_card_and_third_party_price(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    malformed = deepcopy(config)
    malformed["owned_pricing"]["rates"]["bilirubin_device"]["base_daily_toman"] = float("nan")
    with pytest.raises(ValueError, match="finite"):
        validate_owned_rate_card(malformed)

    malformed = deepcopy(config)
    malformed["owned_pricing"]["rates"]["bilirubin_device"]["duration_multipliers"]["4-7"] = float("inf")
    with pytest.raises(ValueError, match="finite"):
        validate_owned_rate_card(malformed)

    asset = deepcopy(assets["AST-002"])
    asset["owner_daily_price_toman"] = float("nan")
    with pytest.raises(ValueError, match="finite"):
        quote_listing(asset, 3, "central", config)


def test_task_generation_requires_explicit_status_and_ignores_unconfirmed(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    rental = _csv("confirmed_rentals.csv")[0]
    missing_status = dict(rental)
    missing_status.pop("status")
    with pytest.raises(ValidationError):
        generate_daily_tasks([missing_status], assets, locations, config["logistics"]["planning_date"])

    pending = {**rental, "status": "payment_pending"}
    assert generate_daily_tasks([pending], assets, locations, config["logistics"]["planning_date"]) == []


def test_calendar_records_require_explicit_status_and_expiry_for_holds():
    record = {"booking_id": "B", "asset_id": "A", "start": "2027-01-01T09:00:00",
              "end": "2027-01-02T09:00:00"}
    with pytest.raises(ValidationError):
        BookingCalendarRecord.model_validate(record)
    with pytest.raises(ValidationError, match="hold_expires_at"):
        BookingCalendarRecord.model_validate({**record, "status": "pending_hold"})


def test_booking_feasibility_rejects_existing_record_without_status(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-001")
    malformed_existing = [{k: v for k, v in existing[0].items() if k != "status"}]
    with pytest.raises(ValidationError):
        evaluate_booking_request(req, assets, owners, locations, malformed_existing, config)


def test_scenario_config_rejects_nonfinite_and_negative_core_parameters(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    bad = deepcopy(config)
    bad["logistics"]["average_vehicle_speed_kmh"] = float("nan")
    with pytest.raises(ValueError, match="finite"):
        validate_scenario_config(bad)
    bad = deepcopy(config)
    bad["logistics"]["distance_cost_per_km_toman"] = -1
    with pytest.raises(ValueError, match="non-negative"):
        validate_scenario_config(bad)
    assert validate_scenario_config(config)["valid"]


def test_owned_price_properties_hold_across_all_regions_and_days(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    categories = config["owned_pricing"]["rates"]
    for category, rate in categories.items():
        for region in rate["region_multipliers"]:
            asset = next(a for a in assets.values()
                         if a["ownership_type"] == "owned" and a["equipment_type"] == category)
            previous_total = -math.inf
            previous_average = math.inf
            for days in range(1, 61):
                quote = quote_listing(asset, days, region, config)
                total = quote["equipment_rental_amount_toman"]
                average = total / days
                assert math.isfinite(total) and total >= previous_total - 1e-8
                assert average <= previous_average + 1e-8
                previous_total, previous_average = total, average


def test_financial_outputs_conform_to_published_json_schema():
    from jsonschema import validate
    schema = json.loads((ROOT / "financial_output_schema.json").read_text(encoding="utf-8"))
    config = json.loads((ROOT / "config" / "scenario.json").read_text(encoding="utf-8"))
    policy = config["financial_policy"]
    for ownership in ("third_party", "owned"):
        result = calculate_transaction_economics(
            ownership, 1_000_000, 0.15, delivery_fee_collected_toman=100_000,
            delivery_cost_toman=80_000, payment_cost_rate=policy["payment_processor_fee_rate"],
            payment_fee_base_toman=1_100_000, support_cost_toman=0, maintenance_cost_toman=0,
            capital_cost_toman=0, expected_risk_cost_toman=0, refundable_deposit_toman=500_000,
            financial_policy=policy,
        )
        validate(instance=result, schema=schema)


def test_financial_policy_rejects_unimplemented_adjustment_modes(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    config = deepcopy(config)
    config["financial_policy"]["refund_treatment"] = "pro_rata"
    with pytest.raises(ValidationError):
        validate_scenario_config(config)


def test_run_metadata_contains_stable_input_and_config_hashes():
    from mepo.schemas import build_run_metadata, stable_payload_hash
    inputs = {"a": 1, "b": [2, 3]}
    config = {"rate": 0.15}
    meta = build_run_metadata("toy", "exact_toy_instance", input_payload=inputs, config_payload=config)
    assert meta["input_hash"] == stable_payload_hash(inputs)
    assert meta["config_hash"] == stable_payload_hash(config)
    assert len(meta["input_hash"]) == 64
    with pytest.raises(ValueError, match="finite"):
        stable_payload_hash({"bad": float("nan")})


def test_boolean_values_are_not_accepted_as_numeric_contract_inputs():
    from pydantic import ValidationError
    from mepo.schemas import RouteTaskInput, VehicleInput, FinancialInput

    with pytest.raises(ValidationError):
        RouteTaskInput.model_validate({
            "task_id": "BOOL-T", "task_type": "supplier_pickup",
            "x_km": True, "y_km": 0, "service_min": 0,
            "earliest_min": 0, "latest_min": 1,
            "load_units": 1, "load_delta": 1,
        })
    with pytest.raises(ValidationError):
        VehicleInput.model_validate({
            "vehicle_id": "BOOL-V", "capacity_units": True,
            "shift_start_min": 0, "shift_end_min": 1,
            "fixed_activation_cost_toman": 0, "cost_per_km_toman": 0,
            "driver_cost_per_hour_toman": 0,
        })
    with pytest.raises(ValidationError):
        FinancialInput.model_validate({
            "ownership_type": "owned", "equipment_rental_amount_toman": 100,
            "commission_rate": True,
        })


def test_config_rejects_boolean_numeric_parameters(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    config = deepcopy(config)
    config["logistics"]["average_vehicle_speed_kmh"] = True
    with pytest.raises(ValueError, match="not boolean"):
        validate_scenario_config(config)


def test_task_generation_does_not_truncate_fractional_service_minutes(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    from mepo.operations.task_generation import generate_daily_tasks
    rental = {
        "booking_id": "FRACTIONAL-SERVICE", "asset_id": "AST-001",
        "customer_location_id": "LOC-C01", "rental_start": "2027-01-05T09:00:00",
        "rental_end": "2027-01-07T09:00:00", "status": "confirmed",
        "source_pickup_service_min": 1.5,
    }
    tasks = generate_daily_tasks([rental], assets, locations, "2027-01-05")
    pickup = next(task for task in tasks if task["task_type"] == "supplier_pickup")
    assert pickup["service_min"] == 1.5  # preserved; never silently truncated to 1


def test_config_rejects_invalid_temporary_hold_minutes(sample_data):
    config, owners, assets, locations, existing, blocks, requests = sample_data
    for bad in (True, 0, -1, 1.5, float("nan"), float("inf")):
        invalid = deepcopy(config)
        invalid["marketplace"]["temporary_hold_minutes"] = bad
        with pytest.raises(ValueError, match="temporary_hold_minutes"):
            validate_scenario_config(invalid)
