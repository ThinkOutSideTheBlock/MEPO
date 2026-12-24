"""Backtesting, out-of-sample validation and policy experiments (MEPO 0.31)."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from hashlib import sha256
import json
from math import sqrt
from statistics import mean
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator, model_validator

from mepo.schemas import FiniteFloat, NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata


class ValidationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class BacktestObservation(ValidationContract):
    observation_id: str = Field(min_length=1)
    model_id: str = Field(min_length=1)
    segment_id: str = Field(min_length=1)
    target_period_start: date
    target_period_end_exclusive: date
    training_end_at: datetime
    prediction_issued_at: datetime
    predicted_value: FiniteFloat
    actual_value: FiniteFloat | None = None
    baseline_predicted_value: FiniteFloat | None = None
    sample_weight: PositiveFinite = 1.0

    @field_validator("training_end_at", "prediction_issued_at")
    @classmethod
    def timestamps_must_be_aware(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("backtest timestamps must include a timezone offset")
        return value

    @model_validator(mode="after")
    def validate_temporal_order(self):
        if self.target_period_end_exclusive <= self.target_period_start:
            raise ValueError("target_period_end_exclusive must follow target_period_start")
        target_start = datetime.combine(self.target_period_start, datetime.min.time(), tzinfo=self.training_end_at.tzinfo)
        if self.training_end_at >= target_start:
            raise ValueError("training_end_at must precede the target period (no temporal leakage)")
        if self.prediction_issued_at >= target_start:
            raise ValueError("prediction_issued_at must precede the target period")
        if self.prediction_issued_at < self.training_end_at:
            raise ValueError("prediction_issued_at cannot precede training_end_at")
        return self


class PolicyExperimentOutcome(ValidationContract):
    policy_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    scenario_probability: UnitInterval
    feasible: StrictBool
    platform_npv_toman: FiniteFloat
    unserved_demand_units: StrictInt = Field(ge=0)
    commitment_shortfall_units: StrictInt = Field(ge=0)
    service_level_shortfall_cost_toman: NonNegativeFinite = 0.0
    run_reference: str = Field(min_length=1)


class SensitivityObservation(ValidationContract):
    parameter_name: str = Field(min_length=1)
    parameter_value: FiniteFloat
    status: Literal["optimal", "feasible_limit", "infeasible", "error"]
    objective_value_toman: FiniteFloat | None = None
    scenario_reference: str = Field(min_length=1)
    is_base_case: StrictBool = False

    @model_validator(mode="after")
    def validate_objective_status(self):
        if self.status in {"optimal", "feasible_limit"} and self.objective_value_toman is None:
            raise ValueError("feasible sensitivity outcomes require objective_value_toman")
        if self.status in {"infeasible", "error"} and self.objective_value_toman is not None:
            raise ValueError("infeasible/error sensitivity outcomes cannot expose objective_value_toman")
        return self


class ValidationExperimentInput(ValidationContract):
    experiment_id: str = Field(min_length=1)
    data_provenance: Literal["observed", "mixed", "synthetic"]
    data_provenance_note: str = Field(min_length=1)
    backtest_observations: list[BacktestObservation] = Field(default_factory=list)
    policy_outcomes: list[PolicyExperimentOutcome] = Field(default_factory=list)
    sensitivity_observations: list[SensitivityObservation] = Field(default_factory=list)
    minimum_group_sample_size: StrictInt = Field(default=30, ge=1)
    downside_confidence_level: UnitInterval = 0.95

    @model_validator(mode="after")
    def validate_experiment(self):
        ids = [row.observation_id for row in self.backtest_observations]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate backtest observation IDs")
        if not 0.5 <= float(self.downside_confidence_level) < 1.0:
            raise ValueError("downside_confidence_level must be in [0.5, 1)")
        if self.policy_outcomes:
            by_policy: dict[str, list[PolicyExperimentOutcome]] = defaultdict(list)
            for row in self.policy_outcomes:
                by_policy[row.policy_id].append(row)
            scenario_sets = []
            for policy_id, rows in by_policy.items():
                scenario_ids = [row.scenario_id for row in rows]
                if len(scenario_ids) != len(set(scenario_ids)):
                    raise ValueError(f"policy {policy_id} has duplicate scenario outcomes")
                if abs(sum(float(row.scenario_probability) for row in rows) - 1.0) > 1e-8:
                    raise ValueError(f"policy {policy_id} scenario probabilities must sum to one")
                scenario_sets.append(set(scenario_ids))
            if any(values != scenario_sets[0] for values in scenario_sets[1:]):
                raise ValueError("all compared policies must use the same scenario set")
        return self


class BacktestMetricSummary(ValidationContract):
    scope: Literal["overall", "segment"]
    segment_id: str | None = None
    sample_count: StrictInt = Field(ge=0)
    missing_actual_count: StrictInt = Field(ge=0)
    zero_actual_count: StrictInt = Field(ge=0)
    mae: NonNegativeFinite | None = None
    rmse: NonNegativeFinite | None = None
    wape: NonNegativeFinite | None = None
    mape_nonzero_actuals: NonNegativeFinite | None = None
    mean_bias: FiniteFloat | None = None
    baseline_sample_count: StrictInt = Field(default=0, ge=0)
    baseline_mae: NonNegativeFinite | None = None
    baseline_rmse: NonNegativeFinite | None = None
    mae_improvement_vs_baseline: FiniteFloat | None = None

    @model_validator(mode="after")
    def validate_scope(self):
        if self.scope == "segment" and not self.segment_id:
            raise ValueError("segment metric summary requires segment_id")
        if self.sample_count == 0 and any(value is not None for value in (self.mae, self.rmse, self.wape, self.mean_bias)):
            raise ValueError("empty backtest metrics must be None")
        return self


class PolicyComparisonSummary(ValidationContract):
    policy_id: str
    scenario_count: StrictInt = Field(ge=1)
    feasible_probability: UnitInterval
    expected_platform_npv_toman: FiniteFloat
    lower_tail_var_npv_toman: FiniteFloat
    lower_tail_cvar_npv_toman: FiniteFloat
    expected_unserved_demand_units: NonNegativeFinite
    expected_commitment_shortfall_units: NonNegativeFinite
    expected_service_level_shortfall_cost_toman: NonNegativeFinite


class SensitivitySummary(ValidationContract):
    parameter_name: str
    scenario_count: StrictInt = Field(ge=1)
    feasible_scenario_count: StrictInt = Field(ge=0)
    failed_scenario_count: StrictInt = Field(ge=0)
    base_case_objective_toman: FiniteFloat | None
    minimum_objective_toman: FiniteFloat | None
    maximum_objective_toman: FiniteFloat | None
    objective_range_toman: NonNegativeFinite | None
    interpretation: str


class ValidationExperimentReport(ValidationContract):
    experiment_id: str
    data_provenance: Literal["observed", "mixed", "synthetic"]
    evidence_status: Literal[
        "synthetic_software_evidence_only",
        "insufficient_observed_evidence",
        "out_of_sample_evaluated",
        "diagnostic_only",
    ]
    backtest_summaries: list[BacktestMetricSummary]
    policy_comparisons: list[PolicyComparisonSummary]
    sensitivity_summaries: list[SensitivitySummary]
    warnings: list[str] = Field(default_factory=list)
    failure_diagnostics: list[str] = Field(default_factory=list)
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    run_metadata: dict[str, Any]


def _hash(payload: object) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _weighted_mean(pairs: list[tuple[float, float]]) -> float:
    total_weight = sum(weight for _, weight in pairs)
    if total_weight <= 0:
        raise ValueError("positive total sample weight is required")
    return sum(value * weight for value, weight in pairs) / total_weight


def _metrics(rows: list[BacktestObservation], scope: str, segment_id: str | None) -> BacktestMetricSummary:
    usable = [row for row in rows if row.actual_value is not None]
    missing = len(rows) - len(usable)
    if not usable:
        return BacktestMetricSummary(
            scope=scope, segment_id=segment_id, sample_count=0,
            missing_actual_count=missing, zero_actual_count=0,
        )
    errors = [(float(row.predicted_value) - float(row.actual_value), float(row.sample_weight)) for row in usable]
    abs_error = [(abs(error), weight) for error, weight in errors]
    mae = _weighted_mean(abs_error)
    rmse = sqrt(_weighted_mean([(error * error, weight) for error, weight in errors]))
    bias = _weighted_mean(errors)
    abs_actual = sum(abs(float(row.actual_value)) * float(row.sample_weight) for row in usable)
    total_weight = sum(float(row.sample_weight) for row in usable)
    weighted_abs_error = sum(abs(float(row.predicted_value) - float(row.actual_value)) * float(row.sample_weight) for row in usable)
    wape = weighted_abs_error / abs_actual if abs_actual > 0 else None
    nonzero = [row for row in usable if abs(float(row.actual_value)) > 1e-12]
    mape = (
        _weighted_mean([
            (abs(float(row.predicted_value) - float(row.actual_value)) / abs(float(row.actual_value)), float(row.sample_weight))
            for row in nonzero
        ])
        if nonzero else None
    )
    baseline_rows = [row for row in usable if row.baseline_predicted_value is not None]
    baseline_mae = baseline_rmse = improvement = None
    if baseline_rows:
        baseline_errors = [
            (float(row.baseline_predicted_value) - float(row.actual_value), float(row.sample_weight))
            for row in baseline_rows
        ]
        baseline_mae = _weighted_mean([(abs(error), weight) for error, weight in baseline_errors])
        baseline_rmse = sqrt(_weighted_mean([(error * error, weight) for error, weight in baseline_errors]))
        candidate_errors_same_rows = [
            (float(row.predicted_value) - float(row.actual_value), float(row.sample_weight))
            for row in baseline_rows
        ]
        candidate_mae_same_rows = _weighted_mean([
            (abs(error), weight) for error, weight in candidate_errors_same_rows
        ])
        if baseline_mae > 0:
            improvement = 1.0 - candidate_mae_same_rows / baseline_mae
    return BacktestMetricSummary(
        scope=scope, segment_id=segment_id, sample_count=len(usable),
        missing_actual_count=missing,
        zero_actual_count=sum(abs(float(row.actual_value)) <= 1e-12 for row in usable),
        mae=mae, rmse=rmse, wape=wape, mape_nonzero_actuals=mape,
        mean_bias=bias, baseline_sample_count=len(baseline_rows), baseline_mae=baseline_mae,
        baseline_rmse=baseline_rmse, mae_improvement_vs_baseline=improvement,
    )


def _lower_tail(values: list[tuple[float, float]], confidence: float) -> tuple[float, float]:
    ordered = sorted(values, key=lambda row: row[0])
    mass = 1.0 - confidence
    cumulative = 0.0
    var = ordered[0][0]
    for value, probability in ordered:
        cumulative += probability
        if cumulative >= mass - 1e-12:
            var = value
            break
    remaining = mass
    total = 0.0
    for value, probability in ordered:
        take = min(probability, remaining)
        total += value * take
        remaining -= take
        if remaining <= 1e-12:
            break
    return var, total / mass


def evaluate_validation_experiment(
    experiment: ValidationExperimentInput | dict[str, Any],
) -> ValidationExperimentReport:
    model = experiment if isinstance(experiment, ValidationExperimentInput) else ValidationExperimentInput.model_validate(experiment)
    warnings: list[str] = []
    diagnostics: list[str] = []
    overall = _metrics(model.backtest_observations, "overall", None)
    backtests = [overall]
    grouped: dict[str, list[BacktestObservation]] = defaultdict(list)
    for row in model.backtest_observations:
        grouped[row.segment_id].append(row)
    for segment_id, rows in sorted(grouped.items()):
        summary = _metrics(rows, "segment", segment_id)
        backtests.append(summary)
        if summary.sample_count < model.minimum_group_sample_size:
            warnings.append(
                f"Small holdout segment {segment_id!r}: n={summary.sample_count}, "
                f"below minimum_group_sample_size={model.minimum_group_sample_size}."
            )

    if overall.sample_count == 0:
        diagnostics.append("No observed holdout actuals are available; prediction accuracy is not estimable.")
    else:
        if overall.wape is None:
            warnings.append("WAPE is undefined because all observed actual values sum to zero.")
        if overall.baseline_mae is None:
            warnings.append("No complete baseline predictions were supplied for baseline comparison.")
        elif overall.mae_improvement_vs_baseline is not None and overall.mae_improvement_vs_baseline < 0:
            diagnostics.append("The evaluated model MAE is worse than the supplied baseline MAE.")
        if overall.sample_count < model.minimum_group_sample_size:
            warnings.append("Overall holdout sample is below the declared minimum evaluation sample size.")

    policy_summaries: list[PolicyComparisonSummary] = []
    by_policy: dict[str, list[PolicyExperimentOutcome]] = defaultdict(list)
    for row in model.policy_outcomes:
        by_policy[row.policy_id].append(row)
    for policy_id, rows in sorted(by_policy.items()):
        probabilities = [float(row.scenario_probability) for row in rows]
        expected_npv = sum(float(row.platform_npv_toman) * p for row, p in zip(rows, probabilities))
        var, cvar = _lower_tail(
            [(float(row.platform_npv_toman), float(row.scenario_probability)) for row in rows],
            float(model.downside_confidence_level),
        )
        feasible_probability = sum(p for row, p in zip(rows, probabilities) if row.feasible)
        policy_summaries.append(PolicyComparisonSummary(
            policy_id=policy_id, scenario_count=len(rows), feasible_probability=feasible_probability,
            expected_platform_npv_toman=expected_npv,
            lower_tail_var_npv_toman=var, lower_tail_cvar_npv_toman=cvar,
            expected_unserved_demand_units=sum(float(row.unserved_demand_units) * p for row, p in zip(rows, probabilities)),
            expected_commitment_shortfall_units=sum(float(row.commitment_shortfall_units) * p for row, p in zip(rows, probabilities)),
            expected_service_level_shortfall_cost_toman=sum(float(row.service_level_shortfall_cost_toman) * p for row, p in zip(rows, probabilities)),
        ))
        if feasible_probability < 1.0 - 1e-8:
            diagnostics.append(f"Policy {policy_id!r} is infeasible in probability mass {1.0 - feasible_probability:.4f}.")

    sensitivity_summaries: list[SensitivitySummary] = []
    by_parameter: dict[str, list[SensitivityObservation]] = defaultdict(list)
    for row in model.sensitivity_observations:
        by_parameter[row.parameter_name].append(row)
    for parameter, rows in sorted(by_parameter.items()):
        feasible_values = [float(row.objective_value_toman) for row in rows if row.objective_value_toman is not None]
        base_rows = [row for row in rows if row.is_base_case]
        if len(base_rows) > 1:
            diagnostics.append(f"Sensitivity parameter {parameter!r} has more than one base-case observation.")
        base_value = float(base_rows[0].objective_value_toman) if base_rows and base_rows[0].objective_value_toman is not None else None
        minimum = min(feasible_values) if feasible_values else None
        maximum = max(feasible_values) if feasible_values else None
        failures = sum(row.status in {"infeasible", "error"} for row in rows)
        interpretation = (
            "One-factor observed scenario range; not a probabilistic forecast or causal effect."
        )
        sensitivity_summaries.append(SensitivitySummary(
            parameter_name=parameter, scenario_count=len(rows),
            feasible_scenario_count=len(feasible_values), failed_scenario_count=failures,
            base_case_objective_toman=base_value,
            minimum_objective_toman=minimum, maximum_objective_toman=maximum,
            objective_range_toman=(maximum - minimum) if minimum is not None and maximum is not None else None,
            interpretation=interpretation,
        ))
        if failures:
            diagnostics.append(f"Sensitivity parameter {parameter!r} has {failures} infeasible/error scenario(s).")

    if model.data_provenance == "synthetic":
        evidence = "synthetic_software_evidence_only"
        warnings.append("Synthetic observations/policies validate code paths only; they do not validate market forecasts or decisions.")
    elif model.data_provenance == "observed" and overall.sample_count >= model.minimum_group_sample_size:
        evidence = "out_of_sample_evaluated"
    elif overall.sample_count > 0 or policy_summaries or sensitivity_summaries:
        evidence = "insufficient_observed_evidence"
    else:
        evidence = "diagnostic_only"

    if not policy_summaries:
        warnings.append("No policy outcome scenarios were supplied; policy comparison is unavailable.")
    if not sensitivity_summaries:
        warnings.append("No sensitivity observations were supplied.")

    input_payload = model.model_dump(mode="json")
    metadata = build_run_metadata(
        model_name="mepo_out_of_sample_validation_and_policy_experiments",
        optimality_scope="chronologically ordered holdout error metrics, policy scenario comparison and one-factor sensitivity summaries",
        assumptions=[
            "training_end_at and prediction_issued_at must precede the target period",
            "weighted error metrics use supplied positive sample weights",
            "policy scenario probabilities are comparable across policies",
            "lower-tail NPV risk uses the declared discrete scenario probabilities",
        ],
        limitations=[
            "backtest report evaluates supplied forecasts and does not fit a forecasting model",
            "baseline metrics and improvement use only observations with both actual and baseline predictions; baseline_sample_count exposes that denominator",
            "policy comparisons are conditional on supplied scenario probabilities and outcome records",
            "sensitivity ranges are not probability distributions or causal effects",
            "no clustered or hierarchical standard errors are estimated",
        ],
        input_payload=input_payload,
        config_payload={
            "minimum_group_sample_size": int(model.minimum_group_sample_size),
            "downside_confidence_level": float(model.downside_confidence_level),
        },
        model_version="0.31.0",
    )
    return ValidationExperimentReport(
        experiment_id=model.experiment_id, data_provenance=model.data_provenance, evidence_status=evidence,
        backtest_summaries=backtests, policy_comparisons=policy_summaries,
        sensitivity_summaries=sensitivity_summaries,
        warnings=warnings, failure_diagnostics=diagnostics,
        input_sha256=_hash(input_payload), run_metadata=metadata,
    )
