"""Export canonical JSON Schemas for MEPO 0.27-1.0 research modules."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mepo.economics.marketplace import MarketplaceEconomicsReport, MarketplaceSegmentSummary, MarketplaceTransactionRecord
from mepo.economics.unified_finance import (
    FinancialCashflowEvent, FinancialScenarioProbability, FinancialScenarioStakeholderResult,
    FinancialStakeholderRiskSummary, UnifiedFinancialPlanReport, UnifiedFinancialPlanningInput,
)
from mepo.operations.multilocation_risk import (
    MultiLocationRiskReport, MultiLocationScenarioResult, MultiLocationServiceScenario,
    ServiceReturnAvailability,
)
from mepo.operations.risk_capacity import (
    RiskAwareCapacityPlan, RiskAwareCapacityScenario, RiskCapacityPeriodDemand,
    RiskCapacityPeriodState, RiskCapacityPurchaseDecision, RiskCapacityScenarioOutcome,
    RiskCapacitySegment, RiskCapacityUncertaintyScenario,
)
from mepo.research.decision_framework import (
    MEPOOnePointZeroInput, MEPOOnePointZeroReport, MEPOPhaseEvidence,
)
from mepo.validation.experiments import (
    BacktestMetricSummary, BacktestObservation, PolicyComparisonSummary,
    PolicyExperimentOutcome, SensitivityObservation, SensitivitySummary,
    ValidationExperimentInput, ValidationExperimentReport,
)

MODELS = {
    "risk_capacity_segment.schema.json": RiskCapacitySegment,
    "risk_capacity_period_demand.schema.json": RiskCapacityPeriodDemand,
    "risk_capacity_period_state.schema.json": RiskCapacityPeriodState,
    "risk_capacity_uncertainty_scenario.schema.json": RiskCapacityUncertaintyScenario,
    "risk_aware_capacity_input.schema.json": RiskAwareCapacityScenario,
    "risk_capacity_purchase_decision.schema.json": RiskCapacityPurchaseDecision,
    "risk_capacity_scenario_outcome.schema.json": RiskCapacityScenarioOutcome,
    "risk_aware_capacity_result.schema.json": RiskAwareCapacityPlan,
    "service_return_availability.schema.json": ServiceReturnAvailability,
    "multilocation_service_scenario.schema.json": MultiLocationServiceScenario,
    "multilocation_scenario_result.schema.json": MultiLocationScenarioResult,
    "multilocation_risk_report.schema.json": MultiLocationRiskReport,
    "marketplace_transaction.schema.json": MarketplaceTransactionRecord,
    "marketplace_segment_summary.schema.json": MarketplaceSegmentSummary,
    "marketplace_economics_report.schema.json": MarketplaceEconomicsReport,
    "financial_scenario_probability.schema.json": FinancialScenarioProbability,
    "financial_cashflow_event.schema.json": FinancialCashflowEvent,
    "unified_financial_input.schema.json": UnifiedFinancialPlanningInput,
    "financial_scenario_stakeholder_result.schema.json": FinancialScenarioStakeholderResult,
    "financial_stakeholder_risk_summary.schema.json": FinancialStakeholderRiskSummary,
    "unified_financial_result.schema.json": UnifiedFinancialPlanReport,
    "backtest_observation.schema.json": BacktestObservation,
    "backtest_metric_summary.schema.json": BacktestMetricSummary,
    "policy_experiment_outcome.schema.json": PolicyExperimentOutcome,
    "policy_comparison_summary.schema.json": PolicyComparisonSummary,
    "sensitivity_observation.schema.json": SensitivityObservation,
    "sensitivity_summary.schema.json": SensitivitySummary,
    "validation_experiment_input.schema.json": ValidationExperimentInput,
    "validation_experiment_result.schema.json": ValidationExperimentReport,
    "mepo_1_0_input.schema.json": MEPOOnePointZeroInput,
    "mepo_1_0_phase_evidence.schema.json": MEPOPhaseEvidence,
    "mepo_1_0_report.schema.json": MEPOOnePointZeroReport,
}


def main() -> None:
    out = ROOT / "schemas" / "research_framework"
    out.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        payload = model.model_json_schema(mode="validation")
        (out / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Exported {len(MODELS)} research-framework schemas to {out}")


if __name__ == "__main__":
    main()
