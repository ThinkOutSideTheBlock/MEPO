"""Validate a de-identified MEPO estimation-data batch against canonical contracts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Type

from pydantic import BaseModel, ValidationError

from mepo.estimation.contracts import (
    AssetRegistryRecord, AssetServiceEventRecord, CostEventRecord, DemandRequestRecord,
    FinancialTransactionRecord, ListingAvailabilitySnapshot, ListingExposureRecord,
    LogisticsCapacityRecord, LogisticsObservationRecord, LocationZoneRecord,
    ObservationMetadataRecord, PurchaseQuoteRecord, RentalDurationRecord,
    RentalExtensionRecord, SupplierContractRecord, TravelTimeMatrixRecord, SegmentMonthCoverageRecord,
    validate_choice_sets, validate_unique_ids,
)
from mepo.estimation.ingestion import CSVValidationError, read_validated_csv


TABLES: dict[str, Type[BaseModel]] = {
    "demand_requests.csv": DemandRequestRecord,
    "rental_episodes.csv": RentalDurationRecord,
    "asset_registry.csv": AssetRegistryRecord,
    "financial_transactions.csv": FinancialTransactionRecord,
    "cost_events.csv": CostEventRecord,
    "supplier_contracts.csv": SupplierContractRecord,
    "listing_availability_daily.csv": ListingAvailabilitySnapshot,
    "rental_extensions.csv": RentalExtensionRecord,
    "asset_service_events.csv": AssetServiceEventRecord,
    "logistics_legs.csv": LogisticsObservationRecord,
    "purchase_quotes.csv": PurchaseQuoteRecord,
    "listing_exposures.csv": ListingExposureRecord,
    "location_zones.csv": LocationZoneRecord,
    "travel_time_matrix.csv": TravelTimeMatrixRecord,
    "logistics_capacity.csv": LogisticsCapacityRecord,
    "segment_month_coverage.csv": SegmentMonthCoverageRecord,
}
REQUIRED = {
    "demand_requests.csv", "rental_episodes.csv", "asset_registry.csv",
    "financial_transactions.csv", "cost_events.csv", "supplier_contracts.csv",
    "segment_month_coverage.csv",
}
UNIQUE_IDS = {
    "demand_requests.csv": "request_id",
    "rental_episodes.csv": "rental_id",
    "asset_registry.csv": "asset_id",
    "financial_transactions.csv": "transaction_id",
    "cost_events.csv": "cost_event_id",
    "supplier_contracts.csv": "contract_id",
    "asset_service_events.csv": "service_event_id",
    "rental_extensions.csv": "extension_event_id",
    "purchase_quotes.csv": "quote_id",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    report: dict = {"status": "valid", "data_dir": str(args.data_dir), "tables": {}, "warnings": [], "errors": []}
    try:
        metadata = ObservationMetadataRecord.model_validate_json(args.metadata.read_text(encoding="utf-8"))
        report["metadata"] = metadata.model_dump(mode="json")
    except (OSError, ValidationError) as exc:
        report["errors"].append(f"metadata: {exc}")
        metadata = None

    loaded: dict[str, list[BaseModel]] = {}
    for filename, model in TABLES.items():
        path = args.data_dir / filename
        if not path.exists():
            if filename in REQUIRED:
                report["errors"].append(f"missing required P0 table: {filename}")
            else:
                report["warnings"].append(f"optional table not supplied: {filename}")
            continue
        try:
            records = read_validated_csv(path, model)
            if filename in UNIQUE_IDS:
                validate_unique_ids(records, UNIQUE_IDS[filename])
            if filename == "listing_exposures.csv":
                validate_choice_sets(records)
            if filename == "segment_month_coverage.csv":
                keys = [(r.equipment_category, r.location_id, r.period_start) for r in records]
                if len(keys) != len(set(keys)):
                    raise ValueError("duplicate equipment_category/location_id/period_start coverage row")
            loaded[filename] = records
            report["tables"][filename] = {"rows": len(records), "status": "valid"}
        except (CSVValidationError, ValueError) as exc:
            report["tables"][filename] = {"status": "invalid", "error": str(exc)}
            report["errors"].append(f"{filename}: {exc}")

    if "demand_requests.csv" in loaded and "rental_episodes.csv" in loaded:
        request_ids = {row.request_id for row in loaded["demand_requests.csv"]}
        orphan_rentals = [row.rental_id for row in loaded["rental_episodes.csv"] if row.request_id not in request_ids]
        if orphan_rentals:
            report["warnings"].append(
                f"{len(orphan_rentals)} rental episode(s) do not link to a demand request; check historical coverage/linkage."
            )
    if "segment_month_coverage.csv" not in loaded:
        report["warnings"].append(
            "No segment_month_coverage.csv supplied; demand estimator will assume complete coverage if run without an explicit coverage map."
        )
    if metadata and metadata.data_provenance == "synthetic":
        report["warnings"].append("Dataset is marked synthetic; estimates must not be presented as market evidence.")
    report["status"] = "invalid" if report["errors"] else "valid_with_warnings" if report["warnings"] else "valid"
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
