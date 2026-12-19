from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys

from mepo.estimation.contracts import (
    AssetRegistryRecord, CostEventRecord, DemandRequestRecord, FinancialTransactionRecord,
    RentalDurationRecord, SegmentMonthCoverageRecord, SupplierContractRecord,
)
from mepo.estimation.ingestion import write_records_csv

ROOT = Path(__file__).resolve().parents[1]
TZ = timezone(timedelta(hours=3, minutes=30))


def test_real_data_validator_accepts_complete_p0_batch_and_warns_about_optional_tables(tmp_path):
    data = tmp_path / "batch"
    data.mkdir()
    write_records_csv(data / "demand_requests.csv", [DemandRequestRecord(
        request_id="REQ-1", request_received_at=datetime(2026, 1, 1, 10, tzinfo=TZ),
        equipment_category="bilirubin_device", location_id="central", outcome="lost_no_availability",
        source_channel="phone",
    )])
    write_records_csv(data / "rental_episodes.csv", [RentalDurationRecord(
        rental_id="R-1", request_id="REQ-1", asset_id="A-1", listing_id="L-1",
        equipment_category="bilirubin_device", location_id="central", channel="owned_listing",
        delivered_at=datetime(2026, 1, 2, tzinfo=TZ), actual_return_at=datetime(2026, 1, 5, tzinfo=TZ),
        termination_status="returned",
    )])
    write_records_csv(data / "asset_registry.csv", [AssetRegistryRecord(
        asset_id="A-1", equipment_category="bilirubin_device", model_name="BD-1",
        channel="owned_listing", owner_id="PLATFORM", location_id="central",
        technical_status="verified_operational",
    )])
    write_records_csv(data / "financial_transactions.csv", [FinancialTransactionRecord(
        transaction_id="TX-1", transaction_role="cash_movement", occurred_at=datetime(2026, 1, 5, tzinfo=TZ),
        transaction_type="customer_rental_payment", direction="inflow", amount_toman=300000,
        status="settled", record_basis="bank_statement", external_reference="BANK-1",
    )])
    write_records_csv(data / "cost_events.csv", [CostEventRecord(
        cost_event_id="C-1", occurred_at=datetime(2026, 1, 5, tzinfo=TZ),
        event_type="cleaning", amount_toman=10000, quantity=1, payer="platform",
        record_basis="actual_invoice", source_reference="INV-1",
    )])
    write_records_csv(data / "supplier_contracts.csv", [SupplierContractRecord(
        contract_id="SC-1", owner_id="OWNER-1", equipment_category="bilirubin_device",
        effective_from=date(2026, 1, 1), commission_rate=0.15,
        maintenance_responsibility="owner", cleaning_responsibility="platform",
        delivery_cost_responsibility="platform", settlement_cycle_days=7,
    )])
    write_records_csv(data / "segment_month_coverage.csv", [SegmentMonthCoverageRecord(
        equipment_category="bilirubin_device", location_id="central", period_start=date(2026, 1, 1),
        calendar_days=31, observed_days=31, coverage_source="CRM export",
    )])
    metadata = tmp_path / "metadata.json"
    metadata.write_text(json.dumps({
        "dataset_id": "BATCH-1", "data_provenance": "observed", "source_system": "CRM+ERP",
        "extraction_timestamp": "2026-02-01T10:00:00+03:30", "observation_start": "2026-01-01",
        "observation_end_exclusive": "2026-02-01", "timezone": "Asia/Tehran", "currency": "TOMAN",
        "coverage_notes": "Complete test batch", "known_missing_periods": [], "transformation_notes": [],
        "prepared_by_role": "data_team", "contains_direct_personal_identifiers": False,
    }), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "examples.estimation.validate_real_data", "--data-dir", str(data), "--metadata", str(metadata)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    report = json.loads(result.stdout)
    assert report["status"] == "valid_with_warnings"
    assert report["tables"]["demand_requests.csv"]["rows"] == 1
    assert any("optional table not supplied" in warning for warning in report["warnings"])
