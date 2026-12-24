"""Economics, finance, pricing and strategic portfolio models."""

from .portfolio import (
    AssetPortfolioPlan,
    AssetPortfolioScenario,
    CohortPortfolioAllocation,
    PortfolioDemandCohort,
    PortfolioSegment,
    SegmentPortfolioDecision,
    build_asset_portfolio_sensitivity,
    solve_asset_portfolio,
)

__all__ = [
    "AssetPortfolioPlan",
    "AssetPortfolioScenario",
    "CohortPortfolioAllocation",
    "PortfolioDemandCohort",
    "PortfolioSegment",
    "SegmentPortfolioDecision",
    "build_asset_portfolio_sensitivity",
    "solve_asset_portfolio",
]

from .stochastic_sourcing import (
    IntegratedSourcingPlan,
    IntegratedSourcingScenario,
    SourcingSegment,
    SourcingUncertaintyState,
    ThirdPartyCapacityScenario,
    solve_integrated_sourcing,
)

__all__ += [
    "IntegratedSourcingPlan",
    "IntegratedSourcingScenario",
    "SourcingSegment",
    "SourcingUncertaintyState",
    "ThirdPartyCapacityScenario",
    "solve_integrated_sourcing",
]

from .lifecycle import (
    AssetLifecycleProfile, AssetLifecycleValuation, LifecycleValuationReport,
    build_lifecycle_valuation_report, value_asset_lifecycle,
)

__all__ += [
    "AssetLifecycleProfile", "AssetLifecycleValuation", "LifecycleValuationReport",
    "build_lifecycle_valuation_report", "value_asset_lifecycle",
]

from .reliability import (
    AssetReliabilityEstimate, ReliabilityGroupEstimate, AssetReliabilityOutput,
    AssetReliabilityRunReport, estimate_asset_reliability,
)
from .maintenance import (
    AssetMaintenanceDecision, MaintenanceAlternative, MaintenanceDecisionReport,
    MaintenanceDecisionScenario, MaintenanceOptionEvaluation,
    continue_alternative_from_reliability_estimate, evaluate_maintenance_decisions,
)

__all__ += [
    "AssetReliabilityEstimate", "ReliabilityGroupEstimate", "AssetReliabilityOutput",
    "AssetReliabilityRunReport", "estimate_asset_reliability",
    "AssetMaintenanceDecision", "MaintenanceAlternative", "MaintenanceDecisionReport",
    "MaintenanceDecisionScenario", "MaintenanceOptionEvaluation",
    "continue_alternative_from_reliability_estimate", "evaluate_maintenance_decisions",
]

from .preventive import (
    MaintenanceTeamCapacity, PreventiveMaintenanceTask, PreventiveMaintenanceScenario,
    PreventiveMaintenanceCandidateEvaluation, PreventiveMaintenanceTaskDecision,
    PreventiveMaintenancePlan, solve_preventive_maintenance_schedule,
)

__all__ += [
    "MaintenanceTeamCapacity", "PreventiveMaintenanceTask", "PreventiveMaintenanceScenario",
    "PreventiveMaintenanceCandidateEvaluation", "PreventiveMaintenanceTaskDecision",
    "PreventiveMaintenancePlan", "solve_preventive_maintenance_schedule",
]

from .condition import (
    AssetConditionObservation, AssetConditionPolicy, AssetConditionAssessment,
    AssetConditionAssessmentReport, assess_asset_conditions,
    apply_condition_assessments_to_preventive_scenario,
    apply_condition_assessments_to_reliability_output,
)
from .spares import (
    MaintenancePartRequirement, SparePartInventory, SparePartSupplierOption,
    SpareAwareMaintenanceScenario, SparePurchaseOrderDecision,
    SpareInventoryProjection, SpareAwareMaintenancePlan,
    solve_spare_aware_maintenance,
)

__all__ += [
    "AssetConditionObservation", "AssetConditionPolicy", "AssetConditionAssessment",
    "AssetConditionAssessmentReport", "assess_asset_conditions",
    "apply_condition_assessments_to_preventive_scenario",
    "apply_condition_assessments_to_reliability_output",
    "MaintenancePartRequirement", "SparePartInventory", "SparePartSupplierOption",
    "SpareAwareMaintenanceScenario", "SparePurchaseOrderDecision",
    "SpareInventoryProjection", "SpareAwareMaintenancePlan",
    "solve_spare_aware_maintenance",
]

from .stochastic_spares import (
    CorrectiveSpareDemand, SupplierDeliveryShock, SpareUncertaintyScenario,
    EmergencySpareSupplierOption, StochasticSparePlanningScenario,
    StochasticFirstStageOrder, StochasticEmergencyOrder, StochasticInventoryDay,
    StochasticUnmetSpareDemand, StochasticSpareScenarioResult,
    StochasticSparePlanningResult, solve_stochastic_spare_planning,
)

__all__ += [
    "CorrectiveSpareDemand", "SupplierDeliveryShock", "SpareUncertaintyScenario",
    "EmergencySpareSupplierOption", "StochasticSparePlanningScenario",
    "StochasticFirstStageOrder", "StochasticEmergencyOrder", "StochasticInventoryDay",
    "StochasticUnmetSpareDemand", "StochasticSpareScenarioResult",
    "StochasticSparePlanningResult", "solve_stochastic_spare_planning",
]

from .multistage_spares import (
    ExistingSparePurchaseOrder, TreeSupplierDeliveryShock, SpareScenarioTreeNode, MultistageSparePlanningScenario,
    MultistageOrderDecision, MultistageInventoryNodeProjection, MultistageNodeCost,
    MultistageLeafCost, MultistageSparePlanningResult, solve_multistage_spare_planning,
)

__all__ += [
    "ExistingSparePurchaseOrder", "TreeSupplierDeliveryShock", "SpareScenarioTreeNode", "MultistageSparePlanningScenario",
    "MultistageOrderDecision", "MultistageInventoryNodeProjection", "MultistageNodeCost",
    "MultistageLeafCost", "MultistageSparePlanningResult", "solve_multistage_spare_planning",
]


from .marketplace import (
    MarketplaceEconomicsReport, MarketplaceSegmentSummary, MarketplaceTransactionRecord,
    summarize_marketplace_economics,
)
from .unified_finance import (
    FinancialCashflowEvent, FinancialScenarioProbability, FinancialScenarioStakeholderResult,
    FinancialStakeholderRiskSummary, UnifiedFinancialPlanReport, UnifiedFinancialPlanningInput,
    build_unified_financial_plan,
)

__all__ += [
    "MarketplaceEconomicsReport", "MarketplaceSegmentSummary", "MarketplaceTransactionRecord",
    "summarize_marketplace_economics", "FinancialCashflowEvent", "FinancialScenarioProbability",
    "FinancialScenarioStakeholderResult", "FinancialStakeholderRiskSummary",
    "UnifiedFinancialPlanReport", "UnifiedFinancialPlanningInput", "build_unified_financial_plan",
]
