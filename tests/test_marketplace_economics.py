from __future__ import annotations

import pytest

from mepo.economics.marketplace import (
    MarketplaceTransactionRecord,
    summarize_marketplace_economics,
)


def test_marketplace_decomposition_separates_platform_owner_and_customer_outcomes():
    rows = [
        MarketplaceTransactionRecord(
            transaction_id="1P-1", segment_id="OXY-CENTRAL",
            equipment_category="oxygen_concentrator", location_id="central",
            channel="owned_listing", transaction_status="completed",
            equipment_rental_gmv_toman=1000,
            customer_delivery_fee_collected_toman=100,
            platform_delivery_cost_toman=80,
            payment_processing_cost_toman=20,
            platform_service_cost_toman=50,
            delivery_fee_treatment="gross_principal",
            source_reference="source-1", data_provenance="synthetic",
        ),
        MarketplaceTransactionRecord(
            transaction_id="3P-1", segment_id="BED-WEST",
            equipment_category="hospital_bed", location_id="west",
            channel="third_party_listing", transaction_status="completed",
            equipment_rental_gmv_toman=2000, commission_rate=0.15,
            actual_owner_remittance_toman=1680,
            owner_service_cost_toman=400,
            owner_minimum_acceptable_net_toman=1500,
            customer_delivery_fee_collected_toman=50,
            platform_delivery_cost_toman=50,
            payment_processing_cost_toman=5,
            platform_service_cost_toman=10,
            customer_stated_value_toman=2500,
            delivery_fee_treatment="net_pass_through",
            source_reference="source-2", data_provenance="synthetic",
        ),
    ]
    report = summarize_marketplace_economics(
        rows,
        dataset_id="test-marketplace",
        data_provenance="synthetic",
        data_provenance_note="Test only",
    )
    one_p, three_p = report.overall_by_channel
    assert one_p.channel == "owned_listing"
    assert one_p.platform_rental_revenue_toman == pytest.approx(1000)
    assert one_p.platform_management_contribution_toman == pytest.approx(950)
    assert three_p.channel == "third_party_listing"
    assert three_p.equipment_rental_gmv_toman == pytest.approx(2000)
    assert three_p.platform_commission_revenue_toman == pytest.approx(300)
    assert three_p.theoretical_owner_remittance_toman == pytest.approx(1700)
    assert three_p.observed_owner_remittance_toman == pytest.approx(1680)
    assert three_p.owner_cash_margin_observed_toman == pytest.approx(1280)
    assert three_p.customer_cash_paid_toman == pytest.approx(2050)
    assert three_p.customer_surplus_proxy_toman == pytest.approx(450)
    assert three_p.owner_participation_surplus_proxy_toman == pytest.approx(180)
    assert three_p.joint_observed_surplus_proxy_toman == pytest.approx(630)
    assert any("causal" in warning for warning in report.warnings)


def test_third_party_gmv_is_not_platform_revenue():
    row = MarketplaceTransactionRecord(
        transaction_id="3P", segment_id="S", equipment_category="wheelchair",
        location_id="A", channel="third_party_listing", transaction_status="completed",
        equipment_rental_gmv_toman=10_000, commission_rate=0.2,
        delivery_fee_treatment="gross_principal",
        source_reference="source-3p", data_provenance="synthetic",
    )
    report = summarize_marketplace_economics(
        [row], dataset_id="gmv-check", data_provenance="synthetic",
        data_provenance_note="Test only",
    )
    summary = report.overall_by_channel[0]
    assert summary.equipment_rental_gmv_toman == 10_000
    assert summary.platform_rental_revenue_toman == 2_000


def test_duplicate_transaction_ids_are_rejected():
    row = MarketplaceTransactionRecord(
        transaction_id="DUP", segment_id="S", equipment_category="wheelchair",
        location_id="A", channel="owned_listing", transaction_status="completed",
        equipment_rental_gmv_toman=100, delivery_fee_treatment="gross_principal", source_reference="d1", data_provenance="synthetic",
    )
    with pytest.raises(ValueError, match="duplicate transaction_id"):
        summarize_marketplace_economics(
            [row, row], dataset_id="dup", data_provenance="synthetic",
            data_provenance_note="Test only",
        )


def test_refunds_are_visible_and_not_silently_assigned_to_a_payer():
    row = MarketplaceTransactionRecord(
        transaction_id="REFUND-1", segment_id="S", equipment_category="wheelchair",
        location_id="A", channel="owned_listing", transaction_status="partially_refunded",
        equipment_rental_gmv_toman=1_000, customer_delivery_fee_collected_toman=100,
        customer_refund_toman=200, delivery_fee_treatment="gross_principal", source_reference="refund-source", data_provenance="synthetic",
    )
    report = summarize_marketplace_economics(
        [row], dataset_id="refund-test", data_provenance="synthetic",
        data_provenance_note="Test only",
    )
    summary = report.overall_by_channel[0]
    assert summary.customer_cash_paid_toman == pytest.approx(900)
    assert summary.refunds_without_payer_attribution_toman == pytest.approx(200)
    assert any("refund payer attribution" in warning for warning in report.warnings)


def test_third_party_commission_and_delivery_treatment_must_be_explicit():
    from pydantic import ValidationError

    base = dict(
        transaction_id="STRICT-3P", segment_id="S", equipment_category="wheelchair",
        location_id="A", channel="third_party_listing", transaction_status="completed",
        equipment_rental_gmv_toman=100, source_reference="strict-source",
        data_provenance="synthetic",
    )
    with pytest.raises(ValidationError, match="commission_rate"):
        MarketplaceTransactionRecord(**{**base, "delivery_fee_treatment": "gross_principal"})
    with pytest.raises(ValidationError, match="delivery_fee_treatment"):
        MarketplaceTransactionRecord(**{**base, "commission_rate": 0.0})
