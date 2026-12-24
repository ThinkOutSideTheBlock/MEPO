"""MEPO 1.0 integrated, evidence-aware decision research framework.

The package composes separately validated research modules. It does not merge
their decision variables into one monolithic solver and does not execute live
customer, payment, logistics or repair operations.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from mepo.economics.marketplace import MarketplaceEconomicsReport
from mepo.economics.portfolio import AssetPortfolioPlan
from mepo.economics.unified_finance import UnifiedFinancialPlanReport
from mepo.estimation.outsourced_service import OutsourcedServiceCalibrationReport
from mepo.operations.multilocation_risk import MultiLocationRiskReport
from mepo.operations.risk_capacity import RiskAwareCapacityPlan
from mepo.validation.experiments import ValidationExperimentReport


class MEPOOnePointZeroContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class MEPOOnePointZeroInput(MEPOOnePointZeroContract):
    report_id: str = Field(min_length=1)
    generated_at: datetime
    outsourced_service_calibration: OutsourcedServiceCalibrationReport
    risk_aware_capacity_plan: RiskAwareCapacityPlan
    multi_location_risk_report: MultiLocationRiskReport
    marketplace_economics_report: MarketplaceEconomicsReport
    unified_financial_plan: UnifiedFinancialPlanReport
    validation_experiment_report: ValidationExperimentReport
    legacy_portfolio_plan: AssetPortfolioPlan | None = None
    operator_interpretation: str = Field(min_length=1)

    @field_validator("generated_at")
    @classmethod
    def generated_at_must_be_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("generated_at must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_cross_module_consistency(self):
        if self.risk_aware_capacity_plan.status not in {
            "optimal", "feasible_limit", "infeasible", "time_limit_no_incumbent", "solver_error"
        }:
            raise ValueError("unknown risk-capacity solver status")
        if self.multi_location_risk_report.scenario_count < 1:
            raise ValueError("multi-location risk report must include at least one scenario")
        if self.marketplace_economics_report.transaction_count < 1:
            raise ValueError("marketplace economics report must include transactions")
        if self.unified_financial_plan.scenario_count < 1:
            raise ValueError("unified financial plan must include scenarios")
        return self


class MEPOPhaseEvidence(MEPOOnePointZeroContract):
    phase: Literal["0.26", "0.27", "0.28", "0.29", "0.30", "0.31", "legacy_portfolio"]
    name: str
    status: str
    input_hash: str | None = None
    output_hash: str | None = None
    provenance: str | None = None
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class MEPOOnePointZeroReport(MEPOOnePointZeroContract):
    report_id: str
    framework_version: str = "1.0.0"
    generated_at: datetime
    package_completeness: Literal["complete", "incomplete"]
    decision_readiness: Literal[
        "synthetic_software_verified",
        "conditional_research_ready",
        "not_empirically_validated",
    ]
    evidence_summary: str
    phase_evidence: list[MEPOPhaseEvidence]
    integrated_indicators: dict[str, float | int | str | None]
    outsourced_service_calibration: OutsourcedServiceCalibrationReport
    risk_aware_capacity_plan: RiskAwareCapacityPlan
    multi_location_risk_report: MultiLocationRiskReport
    marketplace_economics_report: MarketplaceEconomicsReport
    unified_financial_plan: UnifiedFinancialPlanReport
    validation_experiment_report: ValidationExperimentReport
    legacy_portfolio_plan: AssetPortfolioPlan | None = None
    source_hashes: dict[str, str]
    guardrails: list[str]
    operator_interpretation: str
    warnings: list[str]
    limitations: list[str]


def _hash(payload: object) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def build_mepo_one_point_zero_report(
    package: MEPOOnePointZeroInput | dict[str, Any],
) -> MEPOOnePointZeroReport:
    model = package if isinstance(package, MEPOOnePointZeroInput) else MEPOOnePointZeroInput.model_validate(package)

    service = model.outsourced_service_calibration
    capacity = model.risk_aware_capacity_plan
    locations = model.multi_location_risk_report
    marketplace = model.marketplace_economics_report
    finance = model.unified_financial_plan
    validation = model.validation_experiment_report

    phase_evidence = [
        MEPOPhaseEvidence(
            phase="0.26", name="Empirical outsourced-service calibration",
            status="report_present", input_hash=service.input_data_sha256,
            output_hash=_hash(service.model_dump(mode="json")), provenance=service.data_provenance,
            warnings=service.warnings,
            limitations=["Descriptive estimates only; no causal contractor effect is inferred."],
        ),
        MEPOPhaseEvidence(
            phase="0.27", name="Risk-aware asset availability and capacity",
            status=capacity.status, input_hash=capacity.input_sha256,
            output_hash=_hash(capacity.model_dump(mode="json")), provenance=capacity.data_provenance,
            warnings=capacity.limitations,
            limitations=["Scenario recourse is perfect-information; no nonanticipative multi-stage policy is claimed."],
        ),
        MEPOPhaseEvidence(
            phase="0.28", name="Multi-location integrated operations",
            status=f"scenario_probability_feasible={float(locations.probability_mass_feasible):.6f}",
            input_hash=locations.input_sha256,
            output_hash=_hash(locations.model_dump(mode="json")),
            provenance=locations.data_provenance, warnings=locations.warnings, limitations=locations.limitations,
        ),
        MEPOPhaseEvidence(
            phase="0.29", name="Marketplace economics and strategic behaviour",
            status="descriptive_report_present", input_hash=marketplace.input_data_sha256,
            output_hash=_hash(marketplace.model_dump(mode="json")), provenance=marketplace.data_provenance,
            warnings=marketplace.warnings, limitations=marketplace.limitations,
        ),
        MEPOPhaseEvidence(
            phase="0.30", name="Unified financial planning",
            status="financial_plan_present", input_hash=finance.input_sha256,
            output_hash=_hash(finance.model_dump(mode="json")), provenance=finance.data_provenance,
            warnings=finance.warnings, limitations=finance.limitations,
        ),
        MEPOPhaseEvidence(
            phase="0.31", name="Validation and experiment framework",
            status=validation.evidence_status, input_hash=validation.input_sha256,
            output_hash=_hash(validation.model_dump(mode="json")),
            provenance=validation.data_provenance,
            warnings=validation.warnings, limitations=validation.failure_diagnostics,
        ),
    ]
    if model.legacy_portfolio_plan is not None:
        phase_evidence.append(MEPOPhaseEvidence(
            phase="legacy_portfolio", name="Inherited deterministic portfolio NPV model",
            status=model.legacy_portfolio_plan.status,
            input_hash=str(model.legacy_portfolio_plan.run_metadata.get("input_hash", "")) or None,
            output_hash=_hash(model.legacy_portfolio_plan.model_dump(mode="json")),
            provenance=model.legacy_portfolio_plan.data_provenance,
            warnings=[], limitations=["Deterministic model; use its declared scope and assumptions."],
        ))

    provenances = {
        service.data_provenance,
        capacity.data_provenance,
        locations.data_provenance,
        marketplace.data_provenance,
        finance.data_provenance,
        validation.data_provenance,
    }
    if model.legacy_portfolio_plan is not None:
        provenances.add(model.legacy_portfolio_plan.data_provenance)
    validation_is_observed = (
        validation.evidence_status == "out_of_sample_evaluated"
        and provenances <= {"observed"}
    )
    all_core_statuses_feasible = (
        capacity.status in {"optimal", "feasible_limit"}
        and float(locations.probability_mass_feasible) >= 1.0 - 1e-8
    )

    if provenances == {"synthetic"}:
        readiness = "synthetic_software_verified"
        evidence_summary = (
            "Every included core phase uses synthetic software evidence only. "
            "No real-market validity or decision recommendation is established."
        )
    elif validation_is_observed and all_core_statuses_feasible:
        readiness = "conditional_research_ready"
        evidence_summary = (
            "Observed inputs and chronological holdout evaluation are present. Results remain "
            "conditional on data coverage, model assumptions, and the validation report diagnostics."
        )
    else:
        readiness = "not_empirically_validated"
        evidence_summary = (
            "The integrated analytical modules are assembled, but at least one phase is mixed, synthetic, or otherwise lacks the complete observed evidence required to meet the framework's empirical out-of-sample validation conditions."
        )

    warnings = [
        "The 1.0 report composes module-level models; it is not a single globally optimal monolithic formulation.",
        "No live booking, payment, procurement, dispatch, asset-state mutation or repair-execution action is performed.",
        "Independent-owner inventory and prices remain owner-controlled; MEPO does not silently substitute listings.",
        "Outsourced repair capacity, contractor queues, technician assignment, duration and quality remain external observations.",
    ]
    if not all_core_statuses_feasible:
        warnings.append("At least one risk-capacity or multi-location scenario is infeasible or lacks a feasible solver plan.")
    if validation.evidence_status != "out_of_sample_evaluated":
        warnings.append("The validation module does not report sufficient observed out-of-sample evaluation for empirical readiness.")
    if "synthetic" in provenances:
        warnings.append("At least one core module uses synthetic data; this is not evidence of market performance.")

    indicators: dict[str, float | int | str | None] = {
        "risk_capacity_expected_owned_fulfilled_units": float(capacity.expected_owned_fulfilled_units),
        "risk_capacity_expected_owned_unmet_units": float(capacity.expected_owned_unmet_units),
        "risk_capacity_discounted_service_loss_cvar_toman": (
            float(capacity.discounted_service_loss_cvar_toman)
            if capacity.discounted_service_loss_cvar_toman is not None else None
        ),
        "risk_capacity_expected_discounted_service_loss_toman": (
            float(capacity.expected_discounted_service_loss_toman)
            if capacity.expected_discounted_service_loss_toman is not None else None
        ),
        "multi_location_expected_served_units": float(locations.expected_served_units),
        "multi_location_expected_unmet_units": float(locations.expected_unmet_units),
        "marketplace_transaction_count": marketplace.transaction_count,
        "marketplace_platform_management_contribution_toman": sum(
            float(row.platform_management_contribution_toman) for row in marketplace.overall_by_channel
        ),
        "platform_expected_npv_toman": float(finance.platform_expected_npv_toman),
        "platform_lower_tail_cvar_npv_toman": float(finance.platform_lower_tail_cvar_toman),
        "platform_worst_case_working_capital_need_toman": float(finance.platform_worst_case_working_capital_need_toman),
        "validation_evidence_status": validation.evidence_status,
    }

    source_hashes = {
        "0.26_outsourced_service": service.input_data_sha256,
        "0.27_risk_capacity": capacity.input_sha256,
        "0.28_multi_location": locations.input_sha256,
        "0.29_marketplace": marketplace.input_data_sha256,
        "0.30_finance": finance.input_sha256,
        "0.31_validation": validation.input_sha256,
    }
    if model.legacy_portfolio_plan is not None:
        source_hashes["legacy_portfolio"] = str(model.legacy_portfolio_plan.run_metadata.get("input_hash", ""))

    return MEPOOnePointZeroReport(
        report_id=model.report_id,
        generated_at=model.generated_at,
        package_completeness="complete",
        decision_readiness=readiness,
        evidence_summary=evidence_summary,
        phase_evidence=phase_evidence,
        integrated_indicators=indicators,
        outsourced_service_calibration=service,
        risk_aware_capacity_plan=capacity,
        multi_location_risk_report=locations,
        marketplace_economics_report=marketplace,
        unified_financial_plan=finance,
        validation_experiment_report=validation,
        legacy_portfolio_plan=model.legacy_portfolio_plan,
        source_hashes=source_hashes,
        guardrails=[
            "Use real, privacy-safe, provenance-documented observations for empirical decisions.",
            "Keep 1P and 3P demand, assets, inventory and cash economics separate.",
            "Apply hard safety, technical compatibility and asset-release gates outside soft objective trade-offs.",
            "Treat external service turnaround as an observed risk input, never a controllable contractor schedule.",
            "Do not present descriptive associations, synthetic runs or scenario-conditional optima as causal proof.",
            "Do not execute procurement, booking, payment, dispatch or repair operations from this research report.",
        ],
        operator_interpretation=model.operator_interpretation,
        warnings=warnings,
        limitations=[
            "The package validates data/software interfaces and composes estimates; it cannot replace business-side source-data verification.",
            "Scenario recourse plans in 0.27/0.28 are conditional on realized scenario information and do not constitute one nonanticipative operating policy.",
            "Full market welfare requires credible customer and owner value observations and a defined externality boundary.",
            "Financial completeness depends on explicit, reconciled cash-transfer events and opening-balance assumptions.",
            "Empirical readiness requires out-of-sample evaluation on representative observed data; synthetic evidence is never sufficient.",
        ],
    )
