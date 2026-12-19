from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path

import pytest

from mepo.estimation.contracts import (
    AssetRegistryRecord,
    CostEventRecord,
    DemandRequestRecord,
    FinancialTransactionRecord,
    ObservationMetadataRecord,
    RentalDurationRecord,
    SegmentMonthCoverageRecord,
    SupplierContractRecord,
)
from mepo.estimation.ingestion import write_records_csv
from mepo.estimation.pipeline import load_p0_dataset, run_baseline_estimators

TZ = timezone(timedelta(hours=3, minutes=30))


def make_batch(tmp_path: Path, *, observed_days: int = 31):
    data = tmp_path / "batch"
    data.mkdir()
    requests = [DemandRequestRecord(
        request_id="REQ-1",
        customer_anon_id="CUS-1",
        request_received_at=datetime(2026, 1, 5, 10, tzinfo=TZ),
        equipment_category="bilirubin_device", location_id="central",
        requested_start_at=datetime(2026, 1, 6, 10, tzinfo=TZ), requested_duration_days=5,
        outcome="converted_to_rental", selected_listing_id="LST-1", selected_channel="third_party_listing",
        quoted_rental_amount_toman=300000, quoted_delivery_fee_toman=50000, source_channel="phone",
    ), DemandRequestRecord(
        request_id="REQ-2",
        customer_anon_id="CUS-2",
        request_received_at=datetime(2026, 1, 7, 11, tzinfo=TZ),
        equipment_category="bilirubin_device", location_id="central",
        outcome="lost_no_availability", source_channel="messenger",
    )]
    rentals = [RentalDurationRecord(
        rental_id="RNT-1", request_id="REQ-1", asset_id="AST-1", listing_id="LST-1",
        equipment_category="bilirubin_device", location_id="central", channel="third_party_listing",
        delivered_at=datetime(2026, 1, 6, 12, tzinfo=TZ),
        actual_return_at=datetime(2026, 1, 14, 12, tzinfo=TZ), termination_status="returned",
    )]
    assets = [AssetRegistryRecord(
        asset_id="AST-1", equipment_category="bilirubin_device", model_name="BD-X",
        channel="third_party_listing", owner_id="OWNER-1", location_id="central",
        vehicle_load_units=1, technical_status="verified_operational",
    )]
    txs = [FinancialTransactionRecord(
        transaction_id="TX-1", transaction_role="cash_movement", occurred_at=datetime(2026, 1, 6, 12, tzinfo=TZ),
        transaction_type="customer_rental_payment", direction="inflow", amount_toman=300000,
        status="settled", rental_id="RNT-1", owner_id="OWNER-1", channel="third_party_listing",
        record_basis="bank_statement", external_reference="BANK-1",
    )]
    costs = [CostEventRecord(
        cost_event_id="COST-1", occurred_at=datetime(2026, 1, 6, 12, tzinfo=TZ),
        event_type="delivery", amount_toman=20000, booking_id="BOOK-1", rental_id="RNT-1",
        asset_id="AST-1", equipment_category="bilirubin_device", location_id="central",
        payer="platform", record_basis="actual_invoice", source_reference="INV-1",
    )]
    contracts = [SupplierContractRecord(
        contract_id="SC-1", owner_id="OWNER-1", equipment_category="bilirubin_device",
        effective_from=date(2025, 1, 1), commission_rate=0.15,
        maintenance_responsibility="owner", cleaning_responsibility="platform",
        delivery_cost_responsibility="platform", settlement_cycle_days=7,
    )]
    coverage = [SegmentMonthCoverageRecord(
        equipment_category="bilirubin_device", location_id="central", period_start=date(2026, 1, 1),
        calendar_days=31, observed_days=observed_days, coverage_source="CRM export",
        missing_period_note=None if observed_days == 31 else "partial source window",
    )]
    for filename, rows in [
        ("demand_requests.csv", requests), ("rental_episodes.csv", rentals),
        ("asset_registry.csv", assets), ("financial_transactions.csv", txs),
        ("cost_events.csv", costs), ("supplier_contracts.csv", contracts),
        ("segment_month_coverage.csv", coverage),
    ]:
        write_records_csv(data / filename, rows)
    metadata = ObservationMetadataRecord(
        dataset_id="BATCH-TEST", data_provenance="observed", source_system="CRM+ERP",
        extraction_timestamp=datetime(2026, 2, 1, 12, tzinfo=TZ),
        observation_start=date(2026, 1, 1), observation_end_exclusive=date(2026, 2, 1),
        timezone="Asia/Tehran", coverage_notes="Complete test batch", prepared_by_role="data_team",
        contains_direct_personal_identifiers=False,
    )
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(metadata.model_dump_json(), encoding="utf-8")
    return data, metadata_path


def test_real_data_baseline_pipeline_runs_on_complete_p0_batch(tmp_path):
    data, metadata = make_batch(tmp_path)
    report, warnings = run_baseline_estimators(data, metadata)
    assert report.data_provenance == "observed"
    assert report.demand_request_records == 2
    assert report.rental_episode_records == 1
    assert report.source_record_counts["financial_transactions.csv"] == 1
    assert report.source_record_counts["cost_events.csv"] == 1
    assert report.demand_estimates[0].request_count == 2
    assert report.demand_estimates[0].converted_count == 1
    assert report.rental_duration_estimates[0].median_duration_days == pytest.approx(8)
    assert warnings == []

    # Exercise the public batch CLI, not just the underlying Python function.
    import subprocess
    import sys
    output = tmp_path / "estimation-results"
    result = subprocess.run(
        [sys.executable, "-m", "examples.estimation.run_real_data_estimators",
         "--data-dir", str(data), "--metadata", str(metadata), "--output-dir", str(output)],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    report_json = json.loads((output / "estimation_run.json").read_text(encoding="utf-8"))
    assert report_json["data_provenance"] == "observed"
    assert report_json["source_record_counts"]["supplier_contracts.csv"] == 1


def test_real_data_pipeline_rejects_coverage_exposure_beyond_observation_window(tmp_path):
    data, metadata = make_batch(tmp_path, observed_days=31)
    # Replace metadata with a partial January observation window while leaving 31 days reported.
    raw = json.loads(metadata.read_text(encoding="utf-8"))
    raw["observation_start"] = "2026-01-10"
    raw["observation_end_exclusive"] = "2026-01-21"
    metadata.write_text(json.dumps(raw), encoding="utf-8")
    from mepo.estimation.contracts import DemandRequestRecord
    partial_request = DemandRequestRecord(
        request_id="REQ-1", customer_anon_id="CUS-1",
        request_received_at=datetime(2026, 1, 11, 10, tzinfo=TZ),
        equipment_category="bilirubin_device", location_id="central",
        requested_start_at=datetime(2026, 1, 12, 10, tzinfo=TZ), requested_duration_days=5,
        outcome="converted_to_rental", selected_listing_id="LST-1", selected_channel="third_party_listing",
        quoted_rental_amount_toman=300000, quoted_delivery_fee_toman=50000, source_channel="phone",
    )
    write_records_csv(data / "demand_requests.csv", [partial_request])
    from mepo.estimation.contracts import RentalDurationRecord
    write_records_csv(data / "rental_episodes.csv", [RentalDurationRecord(
        rental_id="RNT-1", request_id="REQ-1", asset_id="AST-1", listing_id="LST-1",
        equipment_category="bilirubin_device", location_id="central", channel="third_party_listing",
        delivered_at=datetime(2026, 1, 12, 12, tzinfo=TZ),
        actual_return_at=datetime(2026, 1, 18, 12, tzinfo=TZ), termination_status="returned",
    )])
    with pytest.raises(ValueError, match="exceeds 11 days"):
        load_p0_dataset(data, metadata)


def test_real_data_pipeline_accepts_correct_partial_month_exposure(tmp_path):
    data, metadata = make_batch(tmp_path, observed_days=11)
    raw = json.loads(metadata.read_text(encoding="utf-8"))
    raw["observation_start"] = "2026-01-10"
    raw["observation_end_exclusive"] = "2026-01-21"
    metadata.write_text(json.dumps(raw), encoding="utf-8")
    # Keep only demand requests in the declared window.
    from mepo.estimation.contracts import DemandRequestRecord
    from datetime import datetime
    partial_requests = [DemandRequestRecord(
        request_id="REQ-PARTIAL", request_received_at=datetime(2026, 1, 11, 12, tzinfo=TZ),
        equipment_category="bilirubin_device", location_id="central", outcome="lost_price",
        source_channel="phone",
    )]
    write_records_csv(data / "demand_requests.csv", partial_requests)
    from mepo.estimation.contracts import RentalDurationRecord
    write_records_csv(data / "rental_episodes.csv", [RentalDurationRecord(
        rental_id="RNT-1", request_id="REQ-1", asset_id="AST-1", listing_id="LST-1",
        equipment_category="bilirubin_device", location_id="central", channel="third_party_listing",
        delivered_at=datetime(2026, 1, 12, 12, tzinfo=TZ),
        actual_return_at=datetime(2026, 1, 18, 12, tzinfo=TZ), termination_status="returned",
    )])
    report, _ = run_baseline_estimators(data, metadata)
    assert report.demand_estimates[0].calendar_days == 11
    assert report.demand_estimates[0].exposure_days == 11
    assert report.demand_estimates[0].coverage_status == "complete"


def test_real_data_pipeline_requires_coverage_for_zero_request_months(tmp_path):
    data, metadata = make_batch(tmp_path, observed_days=31)
    raw = json.loads(metadata.read_text(encoding="utf-8"))
    raw["observation_end_exclusive"] = "2026-03-01"
    raw["extraction_timestamp"] = "2026-03-01T12:00:00+03:30"
    metadata.write_text(json.dumps(raw), encoding="utf-8")
    # February has no request rows and no coverage row. It must not be silently
    # interpreted as zero demand or zero observed exposure.
    with pytest.raises(ValueError, match="missing segment-month coverage.*2026-02-01"):
        load_p0_dataset(data, metadata)
