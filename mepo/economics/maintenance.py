"""Explicit-alternative repair, continue and replacement economics.

The model compares analyst-specified action alternatives. It does not infer
that a repair changes failure risk; each post-action failure rate is an
explicit assumption that must be supported and documented by the analyst.
"""
from __future__ import annotations

from collections import defaultdict
from math import isfinite
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata, stable_payload_hash
from mepo.economics.reliability import AssetReliabilityEstimate, ReliabilityGroupEstimate


class MaintenanceAlternative(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str = Field(min_length=1)
    option_id: str = Field(min_length=1)
    action_kind: Literal["continue", "repair", "replace"]
    upfront_action_cost_toman: NonNegativeFinite = 0.0
    replacement_capex_toman: NonNegativeFinite = 0.0
    scheduled_downtime_hours: NonNegativeFinite = 0.0
    failure_rate_per_1000_operating_hours: NonNegativeFinite
    expected_repair_cost_per_failure_toman: NonNegativeFinite
    expected_repair_duration_hours: NonNegativeFinite
    downtime_opportunity_cost_per_hour_toman: NonNegativeFinite
    terminal_disposal_cost_toman: NonNegativeFinite = 0.0
    terminal_residual_value_toman: NonNegativeFinite = 0.0
    analyst_assumption_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_action_costs(self):
        if not self.asset_id.strip() or not self.option_id.strip():
            raise ValueError("asset_id and option_id must be non-blank")
        if not self.analyst_assumption_note.strip():
            raise ValueError("analyst_assumption_note must be non-blank")
        if self.action_kind == "continue":
            if any(float(value) > 0 for value in (
                self.upfront_action_cost_toman, self.replacement_capex_toman,
                self.scheduled_downtime_hours,
            )):
                raise ValueError("continue option cannot include an upfront action, replacement capex or action downtime")
        elif self.action_kind == "repair":
            if float(self.replacement_capex_toman) > 0:
                raise ValueError("repair option cannot include replacement_capex_toman")
            if float(self.upfront_action_cost_toman) <= 0:
                raise ValueError("repair option requires positive upfront_action_cost_toman")
        elif self.action_kind == "replace":
            if float(self.replacement_capex_toman) <= 0:
                raise ValueError("replace option requires positive replacement_capex_toman")
        return self


def continue_alternative_from_reliability_estimate(
    asset_id: str,
    option_id: str,
    estimate: AssetReliabilityEstimate | ReliabilityGroupEstimate,
    *,
    expected_repair_cost_per_failure_toman: float,
    downtime_opportunity_cost_per_hour_toman: float,
    analyst_assumption_note: str,
    repair_duration_override_hours: float | None = None,
    failure_rate_basis: Literal["point_estimate", "upper_confidence_bound"] = "point_estimate",
    terminal_disposal_cost_toman: float = 0.0,
    terminal_residual_value_toman: float = 0.0,
) -> MaintenanceAlternative:
    """Create a continue baseline from an empirical reliability estimate.

    Cost and downtime-opportunity inputs remain explicit analyst inputs. If no
    completed repair duration was observed, the caller must provide an
    override; the helper never invents MTTR. Choosing the upper confidence
    bound is an explicit conservative alternative to the point estimate.
    """
    if failure_rate_basis == "point_estimate":
        failure_rate = float(estimate.failure_rate_per_1000_operating_hours)
    else:
        failure_rate = float(estimate.failure_rate_ci_upper_per_1000_hours)
    repair_duration = (
        float(estimate.mean_time_to_repair_hours)
        if estimate.mean_time_to_repair_hours is not None
        else repair_duration_override_hours
    )
    if repair_duration is None:
        raise ValueError(
            "no completed repair duration was observed; provide repair_duration_override_hours "
            "with a documented analyst assumption"
        )
    if repair_duration < 0:
        raise ValueError("repair_duration_override_hours must be non-negative")
    note = analyst_assumption_note.strip()
    if not note:
        raise ValueError("analyst_assumption_note must be non-blank")
    note += f" Reliability rate basis: {failure_rate_basis}."
    return MaintenanceAlternative(
        asset_id=asset_id,
        option_id=option_id,
        action_kind="continue",
        failure_rate_per_1000_operating_hours=failure_rate,
        expected_repair_cost_per_failure_toman=expected_repair_cost_per_failure_toman,
        expected_repair_duration_hours=repair_duration,
        downtime_opportunity_cost_per_hour_toman=downtime_opportunity_cost_per_hour_toman,
        terminal_disposal_cost_toman=terminal_disposal_cost_toman,
        terminal_residual_value_toman=terminal_residual_value_toman,
        analyst_assumption_note=note,
    )


class MaintenanceDecisionScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    scenario_id: str = Field(min_length=1)
    horizon_months: StrictInt = Field(gt=0, le=240)
    monthly_required_operating_hours: PositiveFinite
    annual_discount_rate: UnitInterval
    minimum_expected_availability_fraction: UnitInterval | None = None
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str = Field(min_length=1)
    alternatives: list[MaintenanceAlternative] = Field(min_length=2)

    @model_validator(mode="after")
    def validate_option_sets(self):
        if not self.scenario_id.strip() or not self.data_provenance_note.strip():
            raise ValueError("scenario_id and data_provenance_note must be non-blank")
        ids = [x.option_id for x in self.alternatives]
        if len(ids) != len(set(ids)):
            raise ValueError("maintenance option_id values must be unique")
        by_asset: dict[str, list[MaintenanceAlternative]] = defaultdict(list)
        for item in self.alternatives:
            by_asset[item.asset_id].append(item)
        for asset_id, options in by_asset.items():
            if sum(x.action_kind == "continue" for x in options) != 1:
                raise ValueError(f"asset {asset_id!r} must have exactly one continue baseline option")
            if len(options) < 2:
                raise ValueError(f"asset {asset_id!r} needs at least one action alternative besides continue")
        return self


class MaintenanceOptionEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str
    option_id: str
    action_kind: Literal["continue", "repair", "replace"]
    upfront_action_cost_toman: NonNegativeFinite
    replacement_capex_toman: NonNegativeFinite
    upfront_scheduled_downtime_cost_toman: NonNegativeFinite
    expected_failure_count: NonNegativeFinite
    expected_failure_repair_cost_pv_toman: NonNegativeFinite
    expected_failure_downtime_hours: NonNegativeFinite
    expected_failure_downtime_cost_pv_toman: NonNegativeFinite
    expected_total_downtime_hours: NonNegativeFinite
    expected_available_hours: NonNegativeFinite
    expected_availability_fraction: UnitInterval
    terminal_disposal_cost_pv_toman: NonNegativeFinite
    terminal_residual_value_pv_toman: NonNegativeFinite
    expected_total_cost_npv_toman: float
    incremental_cost_vs_continue_toman: float
    analyst_assumption_note: str
    calculation_hash: str


class AssetMaintenanceDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    asset_id: str
    status: Literal["recommendation_available", "no_option_meets_availability_floor"]
    baseline_option_id: str
    recommended_option_id: str | None
    recommended_action_kind: Literal["continue", "repair", "replace"] | None
    recommended_expected_cost_npv_toman: float | None
    expected_cost_savings_vs_continue_toman: float | None
    recommended_expected_availability_fraction: float | None
    option_evaluations: list[MaintenanceOptionEvaluation]


class MaintenanceDecisionReport(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    decision_method: str = "discounted_expected_cost_comparison_of_explicit_continue_repair_replace_alternatives"
    scenario_id: str
    horizon_months: StrictInt
    monthly_required_operating_hours: PositiveFinite
    annual_discount_rate: UnitInterval
    minimum_expected_availability_fraction: UnitInterval | None
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str
    decisions: list[AssetMaintenanceDecision]
    run_metadata: dict


def evaluate_maintenance_decisions(
    scenario: MaintenanceDecisionScenario | dict,
) -> MaintenanceDecisionReport:
    """Select the minimum-NPV explicit action option for each asset.

    Failure counts use E[N] = rate_per_1000_hours * planned_hours / 1000.
    This is an expected-value approximation under a constant failure-rate
    Poisson process. Repairs are assumed to have independent expected cost
    and duration; overlapping repair episodes and capacity interactions
    between assets are not modelled. Monthly costs occur at month-end.
    """
    model = scenario if isinstance(scenario, MaintenanceDecisionScenario) else MaintenanceDecisionScenario.model_validate(scenario)
    months = int(model.horizon_months)
    monthly_hours = float(model.monthly_required_operating_hours)
    total_required_hours = months * monthly_hours
    annual_rate = float(model.annual_discount_rate)
    monthly_rate = (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0
    discount_factors = [1.0 / ((1.0 + monthly_rate) ** month) for month in range(1, months + 1)]
    by_asset: dict[str, list[MaintenanceAlternative]] = defaultdict(list)
    for alternative in model.alternatives:
        by_asset[alternative.asset_id].append(alternative)

    decisions: list[AssetMaintenanceDecision] = []
    all_evaluations: list[MaintenanceOptionEvaluation] = []
    for asset_id, options in sorted(by_asset.items()):
        raw: list[dict] = []
        for option in options:
            rate = float(option.failure_rate_per_1000_operating_hours) / 1000.0
            scheduled_downtime = float(option.scheduled_downtime_hours)
            # The one-time planned action occurs at the start of month 1 and
            # reduces month-1 operating exposure, not all later months.
            monthly_exposure = [max(0.0, monthly_hours - scheduled_downtime)] + [monthly_hours] * (months - 1)
            monthly_failures = [rate * exposure for exposure in monthly_exposure]
            expected_failures = sum(monthly_failures)
            expected_failure_downtime = expected_failures * float(option.expected_repair_duration_hours)
            total_downtime = scheduled_downtime + expected_failure_downtime
            expected_available = max(0.0, total_required_hours - total_downtime)
            availability = min(1.0, expected_available / total_required_hours)
            upfront_scheduled_down_cost = scheduled_downtime * float(option.downtime_opportunity_cost_per_hour_toman)
            repair_cost_pv = sum(
                failures_in_month * float(option.expected_repair_cost_per_failure_toman) * factor
                for failures_in_month, factor in zip(monthly_failures, discount_factors)
            )
            failure_down_cost_pv = sum(
                failures_in_month * float(option.expected_repair_duration_hours)
                * float(option.downtime_opportunity_cost_per_hour_toman) * factor
                for failures_in_month, factor in zip(monthly_failures, discount_factors)
            )
            terminal_factor = discount_factors[-1]
            terminal_disposal_pv = float(option.terminal_disposal_cost_toman) * terminal_factor
            terminal_residual_pv = float(option.terminal_residual_value_toman) * terminal_factor
            total_cost = (
                float(option.upfront_action_cost_toman)
                + float(option.replacement_capex_toman)
                + upfront_scheduled_down_cost
                + repair_cost_pv + failure_down_cost_pv
                + terminal_disposal_pv - terminal_residual_pv
            )
            if not isfinite(total_cost):
                raise ValueError(f"maintenance option {option.option_id!r} produced non-finite cost")
            digest_payload = {
                "scenario": model.model_dump(mode="json"),
                "option": option.model_dump(mode="json"),
                "method": "constant-rate-poisson; expected-failure-costs-at-month-end; action-at-time-zero; terminal-value-at-horizon",
            }
            evaluation = MaintenanceOptionEvaluation(
                asset_id=asset_id,
                option_id=option.option_id,
                action_kind=option.action_kind,
                upfront_action_cost_toman=float(option.upfront_action_cost_toman),
                replacement_capex_toman=float(option.replacement_capex_toman),
                upfront_scheduled_downtime_cost_toman=upfront_scheduled_down_cost,
                expected_failure_count=expected_failures,
                expected_failure_repair_cost_pv_toman=repair_cost_pv,
                expected_failure_downtime_hours=expected_failure_downtime,
                expected_failure_downtime_cost_pv_toman=failure_down_cost_pv,
                expected_total_downtime_hours=total_downtime,
                expected_available_hours=expected_available,
                expected_availability_fraction=availability,
                terminal_disposal_cost_pv_toman=terminal_disposal_pv,
                terminal_residual_value_pv_toman=terminal_residual_pv,
                expected_total_cost_npv_toman=total_cost,
                incremental_cost_vs_continue_toman=0.0,
                analyst_assumption_note=option.analyst_assumption_note,
                calculation_hash=stable_payload_hash(digest_payload),
            )
            raw.append({"option": option, "evaluation": evaluation})
        baseline = next(item["evaluation"] for item in raw if item["option"].action_kind == "continue")
        for item in raw:
            item["evaluation"].incremental_cost_vs_continue_toman = (
                float(item["evaluation"].expected_total_cost_npv_toman)
                - float(baseline.expected_total_cost_npv_toman)
            )
        evaluations = sorted((item["evaluation"] for item in raw), key=lambda x: x.option_id)
        all_evaluations.extend(evaluations)
        eligible = [
            item for item in evaluations
            if model.minimum_expected_availability_fraction is None
            or float(item.expected_availability_fraction) + 1e-10 >= float(model.minimum_expected_availability_fraction)
        ]
        if not eligible:
            decisions.append(AssetMaintenanceDecision(
                asset_id=asset_id, status="no_option_meets_availability_floor",
                baseline_option_id=baseline.option_id, recommended_option_id=None,
                recommended_action_kind=None, recommended_expected_cost_npv_toman=None,
                expected_cost_savings_vs_continue_toman=None,
                recommended_expected_availability_fraction=None,
                option_evaluations=evaluations,
            ))
            continue
        recommended = min(eligible, key=lambda x: (float(x.expected_total_cost_npv_toman), x.option_id))
        decisions.append(AssetMaintenanceDecision(
            asset_id=asset_id,
            status="recommendation_available",
            baseline_option_id=baseline.option_id,
            recommended_option_id=recommended.option_id,
            recommended_action_kind=recommended.action_kind,
            recommended_expected_cost_npv_toman=float(recommended.expected_total_cost_npv_toman),
            expected_cost_savings_vs_continue_toman=(
                float(baseline.expected_total_cost_npv_toman)
                - float(recommended.expected_total_cost_npv_toman)
            ),
            recommended_expected_availability_fraction=float(recommended.expected_availability_fraction),
            option_evaluations=evaluations,
        ))

    metadata = build_run_metadata(
        model_name="asset_maintenance_replacement_decision_analysis",
        optimality_scope="minimum expected discounted cost among the analyst-provided feasible continue, repair and replace alternatives for each asset",
        assumptions=[
            "post-action failure rates and repair durations are analyst-specified per alternative",
            "failure counts use a constant-rate Poisson process over forecast operating hours, with time-zero scheduled downtime deducted from month-1 exposure",
            "expected repair costs and repair downtime costs accrue monthly at month end",
            "upfront repair or replacement cost and planned action downtime occur at time zero",
            "terminal disposal cost and residual value occur at the end of the analysis horizon",
            "availability is an additive expected-downtime approximation capped to [0,1]",
        ],
        limitations=[
            "the model does not infer causal repair effectiveness from before/after observational comparisons",
            "failure events are not simulated as discrete within-rental interruptions in the operational digital twin",
            "repair durations are represented by their analyst-specified expected value, not a distribution",
            "no spare-part inventory, technician scheduling, repair queue, replacement lead time or fleet-wide maintenance resource constraint",
            "no Weibull hazard, condition sensor, usage covariate, competing risk or recurrent-failure dependence",
            "expected downtime may overlap with service windows; the availability metric is a first-order approximation",
            "replacement capex, one-time action cost and residual value are analyst inputs; tax and financing schedules are excluded",
        ],
        input_payload=model.model_dump(mode="json"),
        config_payload={
            "discount_timing": "month_end_recurring_costs; time_zero_actions; horizon_end_terminal_values",
            "failure_count_model": "constant_rate_poisson_expectation",
            "data_provenance": model.data_provenance,
            "data_provenance_note": model.data_provenance_note,
        },
    )
    return MaintenanceDecisionReport(
        scenario_id=model.scenario_id,
        horizon_months=months,
        monthly_required_operating_hours=monthly_hours,
        annual_discount_rate=annual_rate,
        minimum_expected_availability_fraction=model.minimum_expected_availability_fraction,
        data_provenance=model.data_provenance,
        data_provenance_note=model.data_provenance_note,
        decisions=decisions,
        run_metadata=metadata,
    )
