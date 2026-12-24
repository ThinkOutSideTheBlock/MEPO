from __future__ import annotations

from datetime import date, datetime, timezone
import pytest

from mepo.validation.experiments import (
    BacktestObservation,
    PolicyExperimentOutcome,
    SensitivityObservation,
    ValidationExperimentInput,
    evaluate_validation_experiment,
)

UTC = timezone.utc


def test_backtest_metrics_and_policy_comparisons_are_deterministic():
    rows = [
        BacktestObservation(
            observation_id="o1", model_id="forecast-a", segment_id="central",
            target_period_start=date(2026, 2, 1), target_period_end_exclusive=date(2026, 3, 1),
            training_end_at=datetime(2026, 1, 31, tzinfo=UTC),
            prediction_issued_at=datetime(2026, 1, 31, 12, tzinfo=UTC),
            predicted_value=11, actual_value=10, baseline_predicted_value=12,
        ),
        BacktestObservation(
            observation_id="o2", model_id="forecast-a", segment_id="central",
            target_period_start=date(2026, 3, 1), target_period_end_exclusive=date(2026, 4, 1),
            training_end_at=datetime(2026, 2, 28, tzinfo=UTC),
            prediction_issued_at=datetime(2026, 2, 28, 12, tzinfo=UTC),
            predicted_value=18, actual_value=20, baseline_predicted_value=15,
        ),
    ]
    policies = [
        PolicyExperimentOutcome(policy_id="base", scenario_id="normal", scenario_probability=0.8,
                               feasible=True, platform_npv_toman=100, unserved_demand_units=2,
                               commitment_shortfall_units=0, run_reference="base-normal"),
        PolicyExperimentOutcome(policy_id="base", scenario_id="stress", scenario_probability=0.2,
                               feasible=True, platform_npv_toman=-50, unserved_demand_units=8,
                               commitment_shortfall_units=1, run_reference="base-stress"),
        PolicyExperimentOutcome(policy_id="risk-aware", scenario_id="normal", scenario_probability=0.8,
                               feasible=True, platform_npv_toman=90, unserved_demand_units=1,
                               commitment_shortfall_units=0, run_reference="risk-normal"),
        PolicyExperimentOutcome(policy_id="risk-aware", scenario_id="stress", scenario_probability=0.2,
                               feasible=True, platform_npv_toman=20, unserved_demand_units=3,
                               commitment_shortfall_units=0, run_reference="risk-stress"),
    ]
    sensitivity = [
        SensitivityObservation(parameter_name="repair_p90", parameter_value=48,
                               status="optimal", objective_value_toman=1000,
                               scenario_reference="p90-48", is_base_case=True),
        SensitivityObservation(parameter_name="repair_p90", parameter_value=72,
                               status="optimal", objective_value_toman=1200,
                               scenario_reference="p90-72"),
    ]
    report = evaluate_validation_experiment(ValidationExperimentInput(
        experiment_id="test-0.31", data_provenance="observed",
        data_provenance_note="Chronological holdout test fixture.",
        backtest_observations=rows, policy_outcomes=policies,
        sensitivity_observations=sensitivity, minimum_group_sample_size=2,
    ))
    overall = report.backtest_summaries[0]
    assert overall.sample_count == 2
    assert overall.mae == pytest.approx(1.5)
    assert overall.rmse == pytest.approx((2.5) ** 0.5)
    assert overall.mae_improvement_vs_baseline is not None
    assert overall.baseline_sample_count == 2
    assert report.evidence_status == "out_of_sample_evaluated"
    risk_policy = next(row for row in report.policy_comparisons if row.policy_id == "risk-aware")
    assert risk_policy.expected_platform_npv_toman == pytest.approx(76)
    assert risk_policy.expected_unserved_demand_units == pytest.approx(1.4)
    assert report.sensitivity_summaries[0].objective_range_toman == pytest.approx(200)


def test_temporal_leakage_is_rejected():
    with pytest.raises(ValueError, match="training_end_at must precede"):
        BacktestObservation(
            observation_id="leak", model_id="m", segment_id="s",
            target_period_start=date(2026, 2, 1), target_period_end_exclusive=date(2026, 3, 1),
            training_end_at=datetime(2026, 2, 1, tzinfo=UTC),
            prediction_issued_at=datetime(2026, 2, 1, 1, tzinfo=UTC),
            predicted_value=1, actual_value=1,
        )


def test_synthetic_data_cannot_be_reported_as_empirical_out_of_sample_validation():
    row = BacktestObservation(
        observation_id="syn", model_id="m", segment_id="s",
        target_period_start=date(2026, 2, 1), target_period_end_exclusive=date(2026, 3, 1),
        training_end_at=datetime(2026, 1, 31, tzinfo=UTC),
        prediction_issued_at=datetime(2026, 1, 31, 12, tzinfo=UTC),
        predicted_value=1, actual_value=1,
    )
    report = evaluate_validation_experiment(ValidationExperimentInput(
        experiment_id="synthetic-validation", data_provenance="synthetic",
        data_provenance_note="Synthetic only", backtest_observations=[row],
    ))
    assert report.evidence_status == "synthetic_software_evidence_only"
