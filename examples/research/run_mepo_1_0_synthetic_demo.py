"""Run the complete MEPO 1.0 synthetic integration demonstration.

All records generated here are synthetic software fixtures. The package is
not market validation and does not execute booking, payment, procurement,
dispatch, inventory mutation, or contractor repair operations.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from examples.estimation.generate_synthetic_outsourced_service_data import generate_fixture
from examples.operations.build_toy_integrated_operations import build_scenario as build_multilocation_base
from mepo.economics.marketplace import MarketplaceTransactionRecord, summarize_marketplace_economics
from mepo.economics.unified_finance import (
    FinancialCashflowEvent,
    FinancialScenarioProbability,
    UnifiedFinancialPlanningInput,
    build_unified_financial_plan,
)
from mepo.estimation.outsourced_service import estimate_outsourced_service_calibration
from mepo.estimation.outsourced_service_contracts import OutsourcedServiceObservationDataset
from mepo.operations.multilocation_risk import (
    MultiLocationServiceScenario,
    ServiceReturnAvailability,
    evaluate_multilocation_service_scenarios,
)
from mepo.operations.risk_capacity import (
    RiskAwareCapacityScenario,
    RiskCapacityPeriodDemand,
    RiskCapacityPeriodState,
    RiskCapacitySegment,
    RiskCapacityUncertaintyScenario,
    solve_risk_aware_capacity,
)
from mepo.research.decision_framework import (
    MEPOOnePointZeroInput,
    build_mepo_one_point_zero_report,
)
from mepo.validation.experiments import (
    BacktestObservation,
    PolicyExperimentOutcome,
    SensitivityObservation,
    ValidationExperimentInput,
    evaluate_validation_experiment,
)

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs" / "1.0"
UTC = timezone.utc


def _build_risk_capacity_plan():
    segment_id = "OXY-CENTRAL"
    segment = RiskCapacitySegment(
        segment_id=segment_id,
        equipment_category="oxygen_concentrator",
        location_id="central",
        initial_owned_units=1,
        existing_retirements_by_period=[0, 1],
        max_purchase_units_per_order=1,
        purchase_lead_periods=0,
        useful_life_periods=2,
        acquisition_cost_per_unit_toman=40_000_000,
        terminal_residual_value_per_unit_toman=2_000_000,
        fixed_owned_cost_per_unit_period_toman=300_000,
        platform_contribution_per_fulfilled_unit_toman=20_000_000,
        unmet_demand_penalty_per_unit_toman=50_000_000,
        commitment_shortfall_penalty_per_unit_toman=200_000_000,
    )
    demand = [
        RiskCapacityPeriodDemand(
            segment_id=segment_id, period=1, owned_demand_units=0,
            committed_rental_units=1,
        ),
        RiskCapacityPeriodDemand(
            segment_id=segment_id, period=2, owned_demand_units=1,
            committed_rental_units=0,
            third_party_demand_units=2, third_party_capacity_units=1,
        ),
    ]
    uncertainty = [
        RiskCapacityUncertaintyScenario(
            scenario_id="normal", probability=0.8,
            states=[
                RiskCapacityPeriodState(segment_id=segment_id, period=1, failed_owned_units=0, outsourced_service_unavailable_units=0),
                RiskCapacityPeriodState(segment_id=segment_id, period=2, failed_owned_units=0, outsourced_service_unavailable_units=0),
            ],
        ),
        RiskCapacityUncertaintyScenario(
            scenario_id="service-stress", probability=0.2,
            states=[
                RiskCapacityPeriodState(segment_id=segment_id, period=1, failed_owned_units=0, outsourced_service_unavailable_units=1),
                RiskCapacityPeriodState(segment_id=segment_id, period=2, failed_owned_units=0, outsourced_service_unavailable_units=0),
            ],
        ),
    ]
    return solve_risk_aware_capacity(RiskAwareCapacityScenario(
        scenario_id="mepo-1.0-synthetic-capacity",
        horizon_periods=2,
        capital_budget_toman=45_000_000,
        annual_discount_rate=0.0,
        cvar_confidence_level=0.9,
        risk_aversion_weight=0.1,
        data_provenance="synthetic",
        data_provenance_note="Synthetic integration fixture; not an empirical demand or failure estimate.",
        service_calibration_reference="outputs/1.0/outsourced_service_calibration_report.json",
        reliability_calibration_reference="synthetic-risk-state-fixture",
        segments=[segment],
        period_demand=demand,
        uncertainty_scenarios=uncertainty,
    ))


def _build_multilocation_report():
    base = build_multilocation_base()
    asset = next(row for row in base.assets if not row.purchase_candidate)
    return evaluate_multilocation_service_scenarios(base, [
        MultiLocationServiceScenario(scenario_id="service-available", probability=0.75, asset_availability=[]),
        MultiLocationServiceScenario(
            scenario_id="service-return-period-2", probability=0.25,
            asset_availability=[ServiceReturnAvailability(asset_id=asset.asset_id, available_from_period=2)],
        ),
    ])


def _build_marketplace_report():
    rows = [
        MarketplaceTransactionRecord(
            transaction_id="SYN-1P-001", segment_id="OXY-CENTRAL",
            equipment_category="oxygen_concentrator", location_id="central",
            channel="owned_listing", transaction_status="completed",
            equipment_rental_gmv_toman=12_000_000,
            customer_delivery_fee_collected_toman=800_000,
            platform_delivery_cost_toman=650_000,
            payment_processing_cost_toman=240_000,
            platform_service_cost_toman=500_000,
            delivery_fee_treatment="gross_principal",
            customer_stated_value_toman=15_000_000,
            source_reference="SYNTHETIC-MARKETPLACE-1P-001", data_provenance="synthetic",
        ),
        MarketplaceTransactionRecord(
            transaction_id="SYN-3P-001", segment_id="BED-WEST",
            equipment_category="hospital_bed", location_id="west",
            channel="third_party_listing", transaction_status="completed",
            equipment_rental_gmv_toman=10_000_000, commission_rate=0.15,
            actual_owner_remittance_toman=8_500_000,
            owner_service_cost_toman=3_200_000,
            owner_minimum_acceptable_net_toman=4_800_000,
            customer_delivery_fee_collected_toman=600_000,
            platform_delivery_cost_toman=600_000,
            payment_processing_cost_toman=180_000,
            platform_service_cost_toman=300_000,
            customer_stated_value_toman=12_500_000,
            delivery_fee_treatment="net_pass_through",
            source_reference="SYNTHETIC-MARKETPLACE-3P-001", data_provenance="synthetic",
        ),
    ]
    return summarize_marketplace_economics(
        rows,
        dataset_id="mepo-1.0-synthetic-marketplace",
        data_provenance="synthetic",
        data_provenance_note="Synthetic participant-economics fixture only.",
    )


def _build_financial_report():
    day0 = date(2026, 1, 1)
    events = [
        FinancialCashflowEvent(
            event_id="good-customer", scenario_id="good", event_date=day0,
            from_party="customer", to_party="platform", amount_toman=12_000_000,
            category="customer_rental_payment", source_model="synthetic-demo", source_reference="FIN-G-1",
        ),
        FinancialCashflowEvent(
            event_id="good-owner", scenario_id="good", event_date=day0,
            from_party="platform", to_party="independent_owner", amount_toman=8_500_000,
            category="owner_remittance", source_model="synthetic-demo", source_reference="FIN-G-2",
        ),
        FinancialCashflowEvent(
            event_id="good-logistics", scenario_id="good", event_date=day0 + timedelta(days=2),
            from_party="platform", to_party="external_provider", amount_toman=700_000,
            category="logistics", source_model="synthetic-demo", source_reference="FIN-G-3",
        ),
        FinancialCashflowEvent(
            event_id="bad-customer", scenario_id="stress", event_date=day0,
            from_party="customer", to_party="platform", amount_toman=10_000_000,
            category="customer_rental_payment", source_model="synthetic-demo", source_reference="FIN-S-1",
        ),
        FinancialCashflowEvent(
            event_id="bad-owner", scenario_id="stress", event_date=day0,
            from_party="platform", to_party="independent_owner", amount_toman=8_700_000,
            category="owner_remittance", source_model="synthetic-demo", source_reference="FIN-S-2",
        ),
        FinancialCashflowEvent(
            event_id="bad-repair", scenario_id="stress", event_date=day0 + timedelta(days=1),
            from_party="platform", to_party="external_provider", amount_toman=2_200_000,
            category="outsourced_service", source_model="synthetic-demo", source_reference="FIN-S-3",
        ),
    ]
    return build_unified_financial_plan(UnifiedFinancialPlanningInput(
        plan_id="mepo-1.0-synthetic-financial-plan",
        valuation_date=day0,
        annual_discount_rate=0.0,
        cvar_confidence_level=0.9,
        scenarios=[
            FinancialScenarioProbability(scenario_id="good", probability=0.8),
            FinancialScenarioProbability(scenario_id="stress", probability=0.2),
        ],
        events=events,
        data_provenance="synthetic",
        data_provenance_note="Synthetic cash-flow fixture only; not actual cash ledger data.",
    ))


def _build_validation_report():
    rows = []
    for index, actual in enumerate((10.0, 12.0, 9.0, 14.0), start=1):
        target = date(2026, index + 1, 1)
        training_end = target - timedelta(days=1)
        rows.append(BacktestObservation(
            observation_id=f"BT-{index}", model_id="synthetic-baseline-adjusted-model",
            segment_id="central-oxygen", target_period_start=target,
            target_period_end_exclusive=(date(2026, index + 2, 1)),
            training_end_at=datetime.combine(training_end, datetime.min.time(), tzinfo=UTC),
            prediction_issued_at=datetime.combine(training_end, datetime.min.time(), tzinfo=UTC) + timedelta(hours=1),
            predicted_value=actual + (0.5 if index % 2 else -0.5),
            actual_value=actual, baseline_predicted_value=actual + 1.5,
        ))
    policies = [
        PolicyExperimentOutcome(policy_id="baseline", scenario_id="normal", scenario_probability=0.8,
                                feasible=True, platform_npv_toman=10_000_000, unserved_demand_units=2,
                                commitment_shortfall_units=0, run_reference="SYN-POL-BASE-N"),
        PolicyExperimentOutcome(policy_id="baseline", scenario_id="stress", scenario_probability=0.2,
                                feasible=False, platform_npv_toman=-2_000_000, unserved_demand_units=6,
                                commitment_shortfall_units=1, run_reference="SYN-POL-BASE-S"),
        PolicyExperimentOutcome(policy_id="risk-aware", scenario_id="normal", scenario_probability=0.8,
                                feasible=True, platform_npv_toman=9_000_000, unserved_demand_units=1,
                                commitment_shortfall_units=0, run_reference="SYN-POL-RISK-N"),
        PolicyExperimentOutcome(policy_id="risk-aware", scenario_id="stress", scenario_probability=0.2,
                                feasible=True, platform_npv_toman=1_000_000, unserved_demand_units=2,
                                commitment_shortfall_units=0, run_reference="SYN-POL-RISK-S"),
    ]
    sensitivity = [
        SensitivityObservation(parameter_name="asset_cost", parameter_value=0.9, status="optimal",
                               objective_value_toman=8_500_000, scenario_reference="SYN-SENS-LOW"),
        SensitivityObservation(parameter_name="asset_cost", parameter_value=1.0, status="optimal",
                               objective_value_toman=9_000_000, scenario_reference="SYN-SENS-BASE", is_base_case=True),
        SensitivityObservation(parameter_name="asset_cost", parameter_value=1.1, status="optimal",
                               objective_value_toman=9_600_000, scenario_reference="SYN-SENS-HIGH"),
    ]
    return evaluate_validation_experiment(ValidationExperimentInput(
        experiment_id="mepo-1.0-synthetic-validation",
        data_provenance="synthetic",
        data_provenance_note="Synthetic chronology, policy and sensitivity fixtures; no empirical validity claim.",
        backtest_observations=rows,
        policy_outcomes=policies,
        sensitivity_observations=sensitivity,
        minimum_group_sample_size=4,
        downside_confidence_level=0.9,
    ))


def build_demo_report():
    cases, costs, links, metadata = generate_fixture()
    zone = ZoneInfo(metadata.timezone)
    cutoff = datetime.combine(metadata.observation_end_exclusive, datetime.min.time(), tzinfo=zone)
    service_dataset = OutsourcedServiceObservationDataset(
        metadata=metadata,
        observation_end_exclusive_at=cutoff,
        service_cases=cases,
        cost_events=costs,
        cost_links=links,
    )
    service_report = estimate_outsourced_service_calibration(service_dataset, minimum_group_count=30)
    capacity_report = _build_risk_capacity_plan()
    multi_location_report = _build_multilocation_report()
    marketplace_report = _build_marketplace_report()
    financial_report = _build_financial_report()
    validation_report = _build_validation_report()

    package = MEPOOnePointZeroInput(
        report_id="mepo-1.0-synthetic-integration-demo",
        generated_at=datetime(2026, 7, 1, 12, 0, tzinfo=UTC),
        outsourced_service_calibration=service_report,
        risk_aware_capacity_plan=capacity_report,
        multi_location_risk_report=multi_location_report,
        marketplace_economics_report=marketplace_report,
        unified_financial_plan=financial_report,
        validation_experiment_report=validation_report,
        operator_interpretation=(
            "Synthetic integration run only. The outputs demonstrate interfaces and model mechanics; "
            "they do not establish actual contractor reliability, demand, market welfare or investment value."
        ),
    )
    return build_mepo_one_point_zero_report(package)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = build_demo_report()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / "mepo_1_0_integrated_report.json"
    path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    markdown = [
        "# MEPO 1.0 Integrated Decision Research Demo", "",
        f"- Readiness: **{report.decision_readiness}**",
        f"- Completeness: **{report.package_completeness}**",
        f"- Framework version: `{report.framework_version}`", "",
        "## Evidence boundary", "",
        report.evidence_summary, "",
        "All inputs in this demonstration are synthetic. They are software evidence only.", "",
        "## Phase evidence", "",
        "| Phase | Status | Provenance |", "|---|---|---|",
    ]
    markdown.extend(
        f"| {item.phase} | {item.status} | {item.provenance or 'not applicable'} |"
        for item in report.phase_evidence
    )
    markdown.extend(["", "## Integrated indicators", ""])
    markdown.extend(f"- {key}: {value}" for key, value in report.integrated_indicators.items())
    markdown.extend(["", "## Guardrails", ""])
    markdown.extend(f"- {item}" for item in report.guardrails)
    markdown.extend(["", "## Limitations", ""])
    markdown.extend(f"- {item}" for item in report.limitations)
    (args.output_dir / "mepo_1_0_integrated_report.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(f"readiness={report.decision_readiness}")
    print(f"phase_evidence={len(report.phase_evidence)}")
    print(f"report={path}")


if __name__ == "__main__":
    main()
