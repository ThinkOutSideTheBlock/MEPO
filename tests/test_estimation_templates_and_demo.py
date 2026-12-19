from pathlib import Path
import json
import subprocess
import sys

from mepo.estimation.contracts import (
    AssetRegistryRecord, AssetServiceEventRecord, CostEventRecord, DemandRequestRecord,
    FinancialTransactionRecord, ListingAvailabilitySnapshot, ListingExposureRecord,
    LogisticsCapacityRecord, LogisticsObservationRecord, LocationZoneRecord,
    ObservationMetadataRecord, PurchaseQuoteRecord, RentalDurationRecord,
    RentalExtensionRecord, SupplierContractRecord, TravelTimeMatrixRecord, SegmentMonthCoverageRecord,
)

ROOT = Path(__file__).resolve().parents[1]


def test_all_estimation_template_headers_match_canonical_contracts():
    import csv
    models = {
        "demand_requests_template.csv": DemandRequestRecord,
        "rental_episodes_template.csv": RentalDurationRecord,
        "listing_exposures_template.csv": ListingExposureRecord,
        "listing_availability_daily_template.csv": ListingAvailabilitySnapshot,
        "asset_registry_template.csv": AssetRegistryRecord,
        "supplier_contracts_template.csv": SupplierContractRecord,
        "cost_events_template.csv": CostEventRecord,
        "financial_transactions_template.csv": FinancialTransactionRecord,
        "logistics_legs_template.csv": LogisticsObservationRecord,
        "purchase_quotes_template.csv": PurchaseQuoteRecord,
        "location_zones_template.csv": LocationZoneRecord,
        "travel_time_matrix_template.csv": TravelTimeMatrixRecord,
        "logistics_capacity_template.csv": LogisticsCapacityRecord,
        "rental_extensions_template.csv": RentalExtensionRecord,
        "asset_service_events_template.csv": AssetServiceEventRecord,
        "segment_month_coverage_template.csv": SegmentMonthCoverageRecord,
    }
    for filename, model in models.items():
        with (ROOT / "data/templates/estimation" / filename).open(encoding="utf-8", newline="") as handle:
            header = next(csv.reader(handle))
        assert header == list(model.model_fields)


def test_synthetic_estimation_demo_is_reproducible():
    subprocess.run([sys.executable, "-m", "examples.estimation.generate_synthetic_estimation_data"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "examples.estimation.run_synthetic_estimators"], cwd=ROOT, check=True)
    result = json.loads((ROOT / "outputs/0.4/estimation_demo.json").read_text(encoding="utf-8"))
    assert result["data_provenance"] == "synthetic"
    assert result["demand_request_records"] > 0
    assert result["rental_episode_records"] > 0
    assert len(result["demand_estimates"]) == 24
    assert len(result["rental_duration_estimates"]) > 0
    assert result["run_metadata"]["model_version"] == "0.4.0"
    assert result["run_metadata"]["config_hash"]
    assert all(abs(row["restriction_horizon_days"] - 10.0) < 1e-9
               for row in result["rental_duration_estimates"])


def test_estimation_json_schemas_match_canonical_pydantic_contracts():
    models = {
        "demand_requests.schema.json": DemandRequestRecord,
        "rental_episodes.schema.json": RentalDurationRecord,
        "listing_exposures.schema.json": ListingExposureRecord,
        "listing_availability_daily.schema.json": ListingAvailabilitySnapshot,
        "asset_registry.schema.json": AssetRegistryRecord,
        "supplier_contracts.schema.json": SupplierContractRecord,
        "cost_events.schema.json": CostEventRecord,
        "financial_transactions.schema.json": FinancialTransactionRecord,
        "logistics_legs.schema.json": LogisticsObservationRecord,
        "purchase_quotes.schema.json": PurchaseQuoteRecord,
        "location_zones.schema.json": LocationZoneRecord,
        "travel_time_matrix.schema.json": TravelTimeMatrixRecord,
        "logistics_capacity.schema.json": LogisticsCapacityRecord,
        "rental_extensions.schema.json": RentalExtensionRecord,
        "asset_service_events.schema.json": AssetServiceEventRecord,
        "observation_metadata.schema.json": ObservationMetadataRecord,
        "segment_month_coverage.schema.json": SegmentMonthCoverageRecord,
    }
    from mepo.estimation.demand import MonthlyDemandEstimate
    from mepo.estimation.duration import KaplanMeierStep, RentalDurationEstimate
    from mepo.estimation.results import EstimationRunReport
    from mepo.estimation.choice import (
        ChoiceAlternativeProbability, ChoiceCoefficientEstimate, ChoiceEstimationOutput,
        ChoiceFitReport, ChoiceShareSummary,
    )
    models.update({
        "monthly_demand_estimate.schema.json": MonthlyDemandEstimate,
        "kaplan_meier_step.schema.json": KaplanMeierStep,
        "rental_duration_estimate.schema.json": RentalDurationEstimate,
        "estimation_run_report.schema.json": EstimationRunReport,
        "choice_fit_report.schema.json": ChoiceFitReport,
        "choice_coefficient_estimate.schema.json": ChoiceCoefficientEstimate,
        "choice_alternative_probability.schema.json": ChoiceAlternativeProbability,
        "choice_share_summary.schema.json": ChoiceShareSummary,
        "choice_estimation_output.schema.json": ChoiceEstimationOutput,
    })
    for filename, model in models.items():
        stored = json.loads((ROOT / "schemas/estimation" / filename).read_text(encoding="utf-8"))
        assert stored == model.model_json_schema(mode="validation"), filename
