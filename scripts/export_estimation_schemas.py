"""Regenerate the canonical JSON Schemas for MEPO's estimation contracts."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.estimation.contracts import (
    AssetRegistryRecord, AssetServiceEventRecord, AssetTransferEventRecord, CostEventRecord, DemandRequestRecord,
    FinancialTransactionRecord, ListingAvailabilitySnapshot, ListingExposureRecord,
    LogisticsCapacityRecord, LogisticsObservationRecord, LocationZoneRecord,
    ObservationMetadataRecord, PurchaseQuoteRecord, RentalDurationRecord,
    RentalExtensionRecord, SegmentMonthCoverageRecord, SupplierContractRecord,
    SupplierOfferEventRecord,
    TravelTimeMatrixRecord,
)
from mepo.estimation.demand import MonthlyDemandEstimate
from mepo.estimation.duration import KaplanMeierStep, RentalDurationEstimate
from mepo.estimation.temporal import TemporalExposureRecord, TemporalArrivalProfileEstimate
from mepo.estimation.results import EstimationRunReport
from mepo.estimation.choice import (
    ChoiceAlternativeProbability, ChoiceCoefficientEstimate, ChoiceEstimationOutput,
    ChoiceFitReport, ChoiceShareSummary,
)
from mepo.estimation.transfers import TransferLaneCalibrationReport, TransferLaneEstimate
from mepo.estimation.supplier import (
    SupplierEstimationOutput, SupplierReliabilityReport, SupplierReliabilitySummary,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "schemas" / "estimation"
MODELS = {
    "demand_requests.schema.json": DemandRequestRecord,
    "rental_episodes.schema.json": RentalDurationRecord,
    "listing_exposures.schema.json": ListingExposureRecord,
    "supplier_offer_events.schema.json": SupplierOfferEventRecord,
    "listing_availability_daily.schema.json": ListingAvailabilitySnapshot,
    "cost_events.schema.json": CostEventRecord,
    "asset_registry.schema.json": AssetRegistryRecord,
    "logistics_legs.schema.json": LogisticsObservationRecord,
    "supplier_contracts.schema.json": SupplierContractRecord,
    "purchase_quotes.schema.json": PurchaseQuoteRecord,
    "financial_transactions.schema.json": FinancialTransactionRecord,
    "location_zones.schema.json": LocationZoneRecord,
    "travel_time_matrix.schema.json": TravelTimeMatrixRecord,
    "logistics_capacity.schema.json": LogisticsCapacityRecord,
    "rental_extensions.schema.json": RentalExtensionRecord,
    "asset_service_events.schema.json": AssetServiceEventRecord,
    "asset_transfer_events.schema.json": AssetTransferEventRecord,
    "observation_metadata.schema.json": ObservationMetadataRecord,
    "segment_month_coverage.schema.json": SegmentMonthCoverageRecord,
    "monthly_demand_estimate.schema.json": MonthlyDemandEstimate,
    "kaplan_meier_step.schema.json": KaplanMeierStep,
    "rental_duration_estimate.schema.json": RentalDurationEstimate,
    "temporal_exposure.schema.json": TemporalExposureRecord,
    "temporal_arrival_profile_estimate.schema.json": TemporalArrivalProfileEstimate,
    "estimation_run_report.schema.json": EstimationRunReport,
    "choice_fit_report.schema.json": ChoiceFitReport,
    "choice_coefficient_estimate.schema.json": ChoiceCoefficientEstimate,
    "choice_alternative_probability.schema.json": ChoiceAlternativeProbability,
    "choice_share_summary.schema.json": ChoiceShareSummary,
    "choice_estimation_output.schema.json": ChoiceEstimationOutput,
    "supplier_reliability_summary.schema.json": SupplierReliabilitySummary,
    "supplier_reliability_report.schema.json": SupplierReliabilityReport,
    "supplier_estimation_output.schema.json": SupplierEstimationOutput,
    "transfer_lane_estimate.schema.json": TransferLaneEstimate,
    "transfer_lane_calibration_report.schema.json": TransferLaneCalibrationReport,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        payload = model.model_json_schema(mode="validation")
        (OUT / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Exported {len(MODELS)} estimation schemas to {OUT}")


if __name__ == "__main__":
    main()
