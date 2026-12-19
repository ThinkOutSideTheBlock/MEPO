from mepo.core.booking import evaluate_booking_request
from mepo.economics.finance import calculate_transaction_economics
from mepo.economics.pricing import quote_listing


def test_third_party_price_is_owner_set_and_commission_is_percentage(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    asset = assets["AST-002"]
    quote = quote_listing(asset, 3, "east", config)
    assert quote["price_set_by"] == "independent_owner"
    assert quote["equipment_rental_amount_toman"] == 900000

    result = calculate_transaction_economics(
        "third_party", 900000, 0.15,
        delivery_fee_collected_toman=100000,
        delivery_cost_toman=80000, payment_cost_toman=0, support_cost_toman=0,
        maintenance_cost_toman=0, capital_cost_toman=0, expected_risk_cost_toman=0,
        refundable_deposit_toman=500000,
    )
    assert result["commission_revenue_toman"] == 135000
    assert result["supplier_payout_toman"] == 765000
    assert result["refundable_deposit_excluded_toman"] == 500000
    assert result["platform_contribution_toman"] == 155000


def test_owned_price_comes_from_rate_card(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    quote = quote_listing(assets["AST-001"], 5, "central", config)
    assert quote["price_set_by"] == "platform"
    assert quote["base_daily_price_toman"] == 320000
    assert quote["pricing_method"] == "marginal_tier"
    assert quote["equipment_rental_amount_toman"] == 1561600


def test_unverified_asset_is_rejected(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-010")
    result = evaluate_booking_request(req, assets, owners, locations, existing, config)
    assert not result["feasible"]
    assert "asset_not_verified" in result["reasons"]


def test_calendar_overlap_is_rejected(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-019")
    result = evaluate_booking_request(req, assets, owners, locations, existing, config)
    assert not result["feasible"]
    assert any(reason.startswith("asset_calendar_conflict") for reason in result["reasons"])


def test_technical_mismatch_is_rejected(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-018")
    result = evaluate_booking_request(req, assets, owners, locations, existing, config)
    assert not result["feasible"]
    assert "technical_capability_mismatch" in result["reasons"]


def test_third_party_listing_requires_owner_confirmation_by_default(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-003")
    result = evaluate_booking_request(req, assets, owners, locations, existing, config)
    assert result["feasible"]
    assert result["requires_owner_confirmation"] is True
    assert result["next_status"] == "awaiting_owner_confirmation"


def test_expired_temporary_hold_does_not_block_listing(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-001")
    expired_hold = {
        "booking_id": "OLD-HOLD",
        "asset_id": "AST-001",
        "start": "2027-01-09T09:00:00",
        "end": "2027-01-10T09:00:00",
        "status": "pending_hold",
        "hold_expires_at": "2027-01-01T07:00:00",
    }
    result = evaluate_booking_request(req, assets, owners, locations, existing + [expired_hold], config,
                                      evaluation_time="2027-01-01T08:30:00")
    assert result["feasible"]


def test_active_asset_availability_block_is_respected(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-001")
    block = {
        "block_id": "MAINT-001",
        "asset_id": "AST-001",
        "start": "2027-01-09T08:00:00",
        "end": "2027-01-09T12:00:00",
        "active": "1",
    }
    result = evaluate_booking_request(req, assets, owners, locations, existing, config,
                                      availability_blocks=[block])
    assert not result["feasible"]
    assert "asset_availability_block:MAINT-001" in result["reasons"]


def test_batch_creates_provisional_conflict_hold(sample_data):
    from mepo.core.booking import evaluate_batch

    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r.copy() for r in requests if r["booking_request_id"] == "REQ-001")
    duplicate = req.copy()
    duplicate["booking_request_id"] = "REQ-001-DUP"
    results = evaluate_batch([req, duplicate], assets, owners, locations, existing, config,
                             availability_blocks=availability_blocks)
    results_by_id = {r["booking_request_id"]: r for r in results}
    assert results_by_id["REQ-001"]["feasible"]
    assert not results_by_id["REQ-001-DUP"]["feasible"]
    assert any(reason.startswith("asset_calendar_conflict:HOLD-REQ-001")
               for reason in results_by_id["REQ-001-DUP"]["reasons"])


def test_future_booking_can_be_checked_against_a_current_rental_calendar(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-001")
    assets["AST-001"]["operational_status"] = "rented"
    result = evaluate_booking_request(req, assets, owners, locations, existing, config)
    assert result["feasible"]


def test_hard_blocked_asset_state_is_rejected(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-001")
    assets["AST-001"]["operational_status"] = "maintenance"
    result = evaluate_booking_request(req, assets, owners, locations, existing, config)
    assert not result["feasible"]
    assert "asset_not_operationally_available" in result["reasons"]


def test_owned_rate_card_is_monotone_and_average_daily_price_nonincreasing(sample_data):
    from mepo.economics.pricing import quote_listing, validate_owned_rate_card
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    assert validate_owned_rate_card(config, max_days=60)["valid"]
    for asset in (assets["AST-001"], assets["AST-006"], assets["AST-009"]):
        previous_total = 0
        previous_average = None
        for days in range(1, 61):
            quote = quote_listing(asset, days, "central", config)
            total = quote["equipment_rental_amount_toman"]
            average = total / days
            assert total >= previous_total
            if previous_average is not None:
                assert average <= previous_average + 1e-8
            previous_total, previous_average = total, average


def test_third_party_quote_does_not_mutate_owner_price(sample_data):
    import copy
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    asset = assets["AST-002"]
    before = copy.deepcopy(asset)
    quote_listing(asset, 5, "east", config)
    assert asset == before


def test_payment_fee_rate_is_consistent_across_ownership_types(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    from mepo.economics.finance import calculate_transaction_economics
    rate = config["financial_policy"]["payment_processor_fee_rate"]
    delivery = 100000
    third_party = calculate_transaction_economics(
        "third_party", 1500000, 0.15, delivery_fee_collected_toman=delivery, delivery_cost_toman=0,
        payment_cost_rate=rate, payment_fee_base_toman=1600000, support_cost_toman=0,
        maintenance_cost_toman=0, capital_cost_toman=0, expected_risk_cost_toman=0,
        refundable_deposit_toman=0,
    )
    owned = calculate_transaction_economics(
        "owned", 1561600, 0.15, delivery_fee_collected_toman=delivery, delivery_cost_toman=0,
        payment_cost_rate=rate, payment_fee_base_toman=1661600, support_cost_toman=0,
        maintenance_cost_toman=0, capital_cost_toman=0, expected_risk_cost_toman=0,
        refundable_deposit_toman=0,
    )
    assert abs(third_party["payment_cost_toman"] / third_party["payment_fee_base_toman"] - rate) < 1e-12
    assert abs(owned["payment_cost_toman"] / owned["payment_fee_base_toman"] - rate) < 1e-12


def test_finance_output_pins_treatments_and_disclaims_lifecycle_comparison(sample_data):
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    result = calculate_transaction_economics(
        "owned", 1000000, 0.15, delivery_fee_collected_toman=0, delivery_cost_toman=0,
        payment_cost_toman=8000, support_cost_toman=0, maintenance_cost_toman=0,
        capital_cost_toman=0, expected_risk_cost_toman=0, refundable_deposit_toman=0,
        financial_policy=config["financial_policy"],
    )
    assert result["commission_base_treatment"] == "gross_equipment_rental"
    assert result["delivery_fee_treatment"] == "gross_principal"
    assert result["deposit_treatment"] == "liability_excluded_from_gmv"
    assert result["contribution_measure"] == "management_contribution_not_ifrs_revenue"
    assert result["economic_comparison_valid"] is False
    assert all(value is None for value in result["lifecycle_inputs_present"].values())


def test_provisional_hold_requires_expiry_and_evaluation_clock(sample_data):
    import pytest
    config, owners, assets, locations, existing, availability_blocks, requests = sample_data
    req = next(r for r in requests if r["booking_request_id"] == "REQ-001")
    active_hold = {
        "booking_id": "ACTIVE-HOLD", "asset_id": "AST-001",
        "start": "2027-01-09T09:00:00", "end": "2027-01-10T09:00:00",
        "status": "owner_pending", "hold_expires_at": "2027-01-08T00:00:00",
    }
    with pytest.raises(ValueError, match="evaluation_time is required"):
        evaluate_booking_request(req, assets, owners, locations, existing + [active_hold], config)
    with pytest.raises(Exception, match="hold_expires_at"):
        evaluate_booking_request(req, assets, owners, locations, existing + [{
            **active_hold, "hold_expires_at": None,
        }], config, evaluation_time="2027-01-07T00:00:00")


def test_finance_rejects_omitted_costs_instead_of_silently_zeroing():
    import pytest
    from pydantic import ValidationError
    from mepo.economics.finance import calculate_transaction_economics
    with pytest.raises(ValidationError):
        calculate_transaction_economics(
            "third_party", 1_000_000, 0.15,
            delivery_fee_collected_toman=0,
            delivery_cost_toman=0,
            payment_cost_toman=0,
            # support, maintenance, capital, expected-risk and deposit are
            # deliberately omitted: they must not silently become zero.
        )
