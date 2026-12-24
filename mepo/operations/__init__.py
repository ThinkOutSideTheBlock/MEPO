"""Operations-research models for MEPO.

Legacy and new solvers remain in their domain modules; the explicit exports
below cover the risk-aware and multi-location research increments.
"""

from .risk_capacity import (
    RiskAwareCapacityPlan, RiskAwareCapacityScenario, RiskCapacityPeriodDemand,
    RiskCapacityPeriodState, RiskCapacityPurchaseDecision, RiskCapacityScenarioOutcome,
    RiskCapacitySegment, RiskCapacityUncertaintyScenario, solve_risk_aware_capacity,
)
from .multilocation_risk import (
    MultiLocationRiskReport, MultiLocationScenarioResult, MultiLocationServiceScenario,
    ServiceReturnAvailability, evaluate_multilocation_service_scenarios,
)

__all__ = [
    "RiskAwareCapacityPlan", "RiskAwareCapacityScenario", "RiskCapacityPeriodDemand",
    "RiskCapacityPeriodState", "RiskCapacityPurchaseDecision", "RiskCapacityScenarioOutcome",
    "RiskCapacitySegment", "RiskCapacityUncertaintyScenario", "solve_risk_aware_capacity",
    "MultiLocationRiskReport", "MultiLocationScenarioResult", "MultiLocationServiceScenario",
    "ServiceReturnAvailability", "evaluate_multilocation_service_scenarios",
]
