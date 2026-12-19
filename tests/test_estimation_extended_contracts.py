from datetime import date, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from mepo.estimation.contracts import (
    AssetServiceEventRecord,
    FinancialTransactionRecord,
    ListingAvailabilitySnapshot,
    LogisticsCapacityRecord,
    LocationZoneRecord,
    ObservationMetadataRecord,
    PurchaseQuoteRecord,
    RentalExtensionRecord,
    SupplierContractRecord,
    TravelTimeMatrixRecord,
)

TZ = timezone(timedelta(hours=3, minutes=30))


def test_availability_snapshot_rejects_inactive_positive_stock():
    with pytest.raises(ValidationError):
        ListingAvailabilitySnapshot(
            snapshot_date=date(2026, 1, 1), listing_id="L1", asset_id="A1", owner_id="O1",
            equipment_category="bilirubin_device", location_id="central", channel="third_party_listing",
            listing_active=False, available_units=1, snapshot_source="system_export",
        )


def test_supplier_contract_commission_is_fraction_in_unit_interval():
    with pytest.raises(ValidationError):
        SupplierContractRecord(
            contract_id="C1", owner_id="O1", equipment_category="bilirubin_device",
            effective_from=date(2026, 1, 1), commission_rate=15,
            maintenance_responsibility="owner", cleaning_responsibility="owner",
            delivery_cost_responsibility="platform", settlement_cycle_days=7,
        )


def test_accepted_extension_requires_new_date_and_amount():
    with pytest.raises(ValidationError):
        RentalExtensionRecord(
            extension_event_id="EXT1", rental_id="R1", requested_at=datetime(2026, 1, 2, tzinfo=TZ),
            previous_planned_return_at=datetime(2026, 1, 3, tzinfo=TZ), outcome="accepted",
        )


def test_completed_service_event_requires_asset_release_time():
    with pytest.raises(ValidationError):
        AssetServiceEventRecord(
            service_event_id="S1", asset_id="A1", service_type="repair",
            unavailable_from=datetime(2026, 1, 1, tzinfo=TZ), status="completed",
        )


def test_location_zone_requires_both_coordinates_or_neither():
    with pytest.raises(ValidationError):
        LocationZoneRecord(
            location_id="Z1", city_id="CITY1", zone_name="central",
            latitude_centroid=35.7, zone_definition="postal_area", source_reference="map-v1",
        )


def test_travel_matrix_rejects_nonzero_self_distance():
    with pytest.raises(ValidationError):
        TravelTimeMatrixRecord(
            origin_location_id="Z1", destination_location_id="Z1", departure_period="all_day",
            distance_km=1, travel_minutes=2, source="manual_estimate",
        )


def test_logistics_capacity_requires_positive_working_shift():
    with pytest.raises(ValidationError):
        LogisticsCapacityRecord(
            resource_id="V1", provider_id="P1", resource_type="contracted_vehicle", vehicle_type="van",
            capacity_units=4, shift_start_minute_local=600, shift_end_minute_local=600,
            fixed_activation_cost_toman=0, cost_per_km_toman=1000, driver_cost_per_hour_toman=50000,
            effective_from=date(2026, 1, 1),
        )


def test_purchase_quote_rejects_expiry_before_quote_date():
    with pytest.raises(ValidationError):
        PurchaseQuoteRecord(
            quote_id="Q1", quote_date=date(2026, 1, 2), vendor_id="V1",
            equipment_category="hospital_bed", model_name="HB-1", location_id="central",
            purchase_price_toman=1_000_000, setup_cost_toman=0,
            delivery_installation_cost_toman=0, purchase_lead_days=3,
            warranty_months=12, quote_valid_until=date(2026, 1, 1), source_reference="quote-1",
        )


def test_financial_transaction_rejects_boolean_amount():
    with pytest.raises(ValidationError):
        FinancialTransactionRecord(
            transaction_id="TX1", transaction_role="cash_movement", occurred_at=datetime(2026, 1, 1, tzinfo=TZ),
            transaction_type="customer_rental_payment", direction="inflow", amount_toman=True,
            status="settled", record_basis="bank_statement", external_reference="stmt-1",
        )


def test_observation_metadata_rejects_direct_personal_identifiers():
    with pytest.raises(ValidationError, match="must not contain direct personal identifiers"):
        ObservationMetadataRecord(
            dataset_id="D1", data_provenance="observed", source_system="ERP",
            extraction_timestamp=datetime(2026, 1, 1, tzinfo=TZ), observation_start=date(2025, 1, 1),
            observation_end_exclusive=date(2026, 1, 1), timezone="Asia/Tehran", currency="TOMAN",
            coverage_notes="Complete export", prepared_by_role="data_team",
            contains_direct_personal_identifiers=True,
        )


def test_segment_month_coverage_requires_true_month_length_and_partial_note():
    from mepo.estimation.contracts import SegmentMonthCoverageRecord
    with pytest.raises(ValidationError):
        SegmentMonthCoverageRecord(
            equipment_category="bilirubin_device", location_id="central", period_start=date(2026, 2, 1),
            calendar_days=31, observed_days=20, coverage_source="CRM export", missing_period_note="source unavailable",
        )
    with pytest.raises(ValidationError):
        SegmentMonthCoverageRecord(
            equipment_category="bilirubin_device", location_id="central", period_start=date(2026, 2, 1),
            calendar_days=28, observed_days=20, coverage_source="CRM export",
        )


def test_observation_metadata_rejects_unknown_iana_timezone():
    with pytest.raises(ValidationError, match="valid IANA timezone"):
        ObservationMetadataRecord(
            dataset_id="D1", data_provenance="observed", source_system="ERP",
            extraction_timestamp=datetime(2026, 1, 1, tzinfo=TZ), observation_start=date(2025, 1, 1),
            observation_end_exclusive=date(2026, 1, 1), timezone="Mars/Olympus", currency="TOMAN",
            coverage_notes="Complete export", prepared_by_role="data_team",
            contains_direct_personal_identifiers=False,
        )


def test_financial_transaction_requires_explicit_transaction_role():
    with pytest.raises(ValidationError, match="transaction_role"):
        FinancialTransactionRecord(
            transaction_id="TX-NO-ROLE", occurred_at=datetime(2026, 1, 1, tzinfo=TZ),
            transaction_type="customer_rental_payment", direction="inflow", amount_toman=1000,
            status="settled", record_basis="bank_statement", external_reference="stmt-no-role",
        )
