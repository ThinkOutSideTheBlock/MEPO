"""Empirical estimation modules for MEPO."""
from .contracts import (
    AssetRegistryRecord,
    CostEventRecord,
    DemandRequestRecord,
    ListingAvailabilitySnapshot,
    ListingExposureRecord,
    SupplierOfferEventRecord,
    LogisticsObservationRecord,
    RentalDurationRecord,
    SupplierContractRecord,
    PurchaseQuoteRecord,
    FinancialTransactionRecord,
    LocationZoneRecord,
    TravelTimeMatrixRecord,
    LogisticsCapacityRecord,
    RentalExtensionRecord,
    AssetServiceEventRecord,
    ObservationMetadataRecord,
    SegmentMonthCoverageRecord,
    validate_choice_sets,
    validate_unique_ids,
)
from .demand import MonthlyDemandEstimate, estimate_monthly_demand, coverage_map_from_records
from .duration import RentalDurationEstimate, grouped_kaplan_meier, kaplan_meier
from .temporal import TemporalExposureRecord, TemporalArrivalProfileEstimate, estimate_temporal_arrival_profiles
from .choice import (
    ChoiceAlternativeProbability,
    ChoiceCoefficientEstimate,
    ChoiceEstimationOutput,
    ChoiceFitReport,
    ChoiceShareSummary,
    estimate_listing_choice,
)
from .transfers import TransferLaneEstimate, TransferLaneCalibrationReport, estimate_transfer_lanes, calibrate_transfer_lanes_from_csv
from .supplier import (
    SupplierEstimationOutput,
    SupplierReliabilityReport,
    SupplierReliabilitySummary,
    estimate_supplier_reliability,
)

__all__ = [
    "AssetRegistryRecord", "CostEventRecord", "DemandRequestRecord",
    "ListingAvailabilitySnapshot", "ListingExposureRecord", "LogisticsObservationRecord",
    "SupplierOfferEventRecord",
    "SupplierContractRecord", "PurchaseQuoteRecord", "FinancialTransactionRecord",
    "LocationZoneRecord", "TravelTimeMatrixRecord", "LogisticsCapacityRecord",
    "RentalExtensionRecord", "AssetServiceEventRecord", "ObservationMetadataRecord",
    "SegmentMonthCoverageRecord",
    "RentalDurationRecord", "MonthlyDemandEstimate", "RentalDurationEstimate",
    "TemporalExposureRecord", "TemporalArrivalProfileEstimate", "estimate_temporal_arrival_profiles",
    "estimate_monthly_demand", "coverage_map_from_records", "kaplan_meier", "grouped_kaplan_meier",
    "validate_choice_sets", "validate_unique_ids", "EstimationRunReport",
    "ChoiceAlternativeProbability", "ChoiceCoefficientEstimate", "ChoiceEstimationOutput",
    "ChoiceFitReport", "ChoiceShareSummary", "estimate_listing_choice",
    "SupplierEstimationOutput", "SupplierReliabilityReport", "SupplierReliabilitySummary",
    "estimate_supplier_reliability",
    "TransferLaneEstimate", "TransferLaneCalibrationReport", "estimate_transfer_lanes", "calibrate_transfer_lanes_from_csv",
    "load_p0_dataset", "run_baseline_estimators",
]

from .results import EstimationRunReport

from .pipeline import load_p0_dataset, run_baseline_estimators


from .outsourced_service_contracts import (
    OutsourcedServiceCaseRecord, OutsourcedServiceCostLinkRecord,
    OutsourcedServiceObservationDataset,
)
from .outsourced_service import (
    AalenJohansenStep, OutsourcedServiceCalibrationReport,
    OutsourcedServiceCostDataQuality, OutsourcedServiceCostDistribution,
    OutsourcedServiceReworkSummary, OutsourcedServiceSLASummary,
    OutsourcedServiceStageEstimate, estimate_outsourced_service_calibration,
)

__all__ += [
    "OutsourcedServiceCaseRecord", "OutsourcedServiceCostLinkRecord",
    "OutsourcedServiceObservationDataset", "AalenJohansenStep",
    "OutsourcedServiceCalibrationReport", "OutsourcedServiceCostDataQuality",
    "OutsourcedServiceCostDistribution", "OutsourcedServiceReworkSummary",
    "OutsourcedServiceSLASummary", "OutsourcedServiceStageEstimate",
    "estimate_outsourced_service_calibration",
]
