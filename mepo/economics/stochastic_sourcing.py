"""Scenario-based integrated sourcing and owned-fleet planning for MEPO 0.8.

This strategic two-stage stochastic MILP chooses owned-equipment purchases before
uncertainty is revealed, then allocates fulfilment by the already-selected
listing channel after each demand/supply scenario is observed. It does not
substitute listings, change owner asking prices, or create bookings.
"""
from __future__ import annotations

from math import ceil, isfinite
from typing import Any, Literal

import numpy as np
import scipy
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from mepo.economics.portfolio import PortfolioDemandCohort, _discount_factor, _unit_contribution
from mepo.schemas import (
    FiniteFloat,
    ModelRunMetadata,
    NonNegativeFinite,
    PositiveFinite,
    UnitInterval,
    build_run_metadata,
)

MODEL_NAME = "scenario_based_integrated_sourcing_and_owned_fleet_optimization"
MODEL_VERSION = "0.8.0"


class SourcingSegment(BaseModel):
    """One homogeneous equipment-category/location pool."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    initial_owned_units: StrictInt = Field(ge=0)
    max_new_purchase_units: StrictInt = Field(ge=0)
    acquisition_cost_per_unit_toman: NonNegativeFinite
    purchase_lead_days: StrictInt = Field(ge=0)
    useful_life_days: StrictInt = Field(gt=0)
    terminal_residual_value_per_new_unit_toman: NonNegativeFinite
    fixed_owned_cost_per_unit_per_day_toman: NonNegativeFinite
    maintenance_unavailable_owned_units_by_day: list[StrictInt]
    commission_rate: UnitInterval


class ThirdPartyCapacityScenario(BaseModel):
    """Third-party net capacity available by segment and day in one state."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(min_length=1)
    available_units_by_day: list[StrictInt]

    @model_validator(mode="after")
    def nonnegative_capacity(self):
        if any(value < 0 for value in self.available_units_by_day):
            raise ValueError("third-party capacity must be non-negative integer units")
        return self


class SourcingUncertaintyState(BaseModel):
    """One joint demand-and-supplier-capacity scenario."""

    model_config = ConfigDict(extra="forbid")

    state_id: str = Field(min_length=1)
    probability: PositiveFinite
    probability_lower_bound: UnitInterval | None = None
    probability_upper_bound: UnitInterval | None = None
    third_party_capacity: list[ThirdPartyCapacityScenario]
    demand_cohorts: list[PortfolioDemandCohort]

    @model_validator(mode="after")
    def validate_probability_interval(self):
        if (self.probability_lower_bound is None) != (self.probability_upper_bound is None):
            raise ValueError("probability lower and upper bounds must be supplied together")
        if self.probability_lower_bound is not None:
            lower = float(self.probability_lower_bound)
            upper = float(self.probability_upper_bound)
            nominal = float(self.probability)
            if lower > upper:
                raise ValueError("probability lower bound cannot exceed upper bound")
            if not lower - 1e-10 <= nominal <= upper + 1e-10:
                raise ValueError("nominal state probability must lie inside its probability interval")
        return self


class IntegratedSourcingScenario(BaseModel):
    """Canonical input for two-stage stochastic asset and supplier sourcing."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(min_length=1)
    currency: Literal["TOMAN"] = "TOMAN"
    horizon_days: StrictInt = Field(gt=0)
    annual_discount_rate: UnitInterval
    capital_budget_toman: NonNegativeFinite
    payment_processor_fee_rate: UnitInterval
    delivery_fee_treatment: Literal["gross_principal", "net_pass_through"] = "gross_principal"
    data_provenance: Literal["synthetic", "observed", "mixed"]
    data_provenance_note: str = Field(min_length=1)
    risk_aversion_weight: NonNegativeFinite = 0.0
    shortfall_target_npv_toman: FiniteFloat = 0.0
    cvar_confidence_level: UnitInterval = 0.95
    minimum_system_fulfilment_rate: UnitInterval | None = None
    chance_constraint_epsilon: UnitInterval | None = None
    segments: list[SourcingSegment]
    uncertainty_states: list[SourcingUncertaintyState]

    @model_validator(mode="after")
    def validate_scenario(self):
        if not self.segments:
            raise ValueError("at least one sourcing segment is required")
        if not self.uncertainty_states:
            raise ValueError("at least one uncertainty state is required")
        if any(value < 0 for segment in self.segments
               for value in segment.maintenance_unavailable_owned_units_by_day):
            raise ValueError("maintenance-unavailable owned units must be non-negative")
        if not 0 < self.cvar_confidence_level < 1:
            raise ValueError("cvar_confidence_level must be strictly between zero and one")
        if (self.minimum_system_fulfilment_rate is None) != (self.chance_constraint_epsilon is None):
            raise ValueError("minimum_system_fulfilment_rate and chance_constraint_epsilon must be supplied together")
        if self.minimum_system_fulfilment_rate is not None:
            if not 0 < float(self.minimum_system_fulfilment_rate) <= 1:
                raise ValueError("minimum_system_fulfilment_rate must be in (0, 1]")
            if not 0 <= float(self.chance_constraint_epsilon) < 1:
                raise ValueError("chance_constraint_epsilon must be in [0, 1)")
        segment_ids = [segment.segment_id for segment in self.segments]
        if len(segment_ids) != len(set(segment_ids)):
            raise ValueError("segment_id values must be unique")
        segment_map = {segment.segment_id: segment for segment in self.segments}
        if abs(sum(float(state.probability) for state in self.uncertainty_states) - 1.0) > 1e-8:
            raise ValueError("uncertainty-state probabilities must sum to 1")
        state_ids = [state.state_id for state in self.uncertainty_states]
        if len(state_ids) != len(set(state_ids)):
            raise ValueError("state_id values must be unique")
        probability_lowers = [
            float(state.probability_lower_bound if state.probability_lower_bound is not None else state.probability)
            for state in self.uncertainty_states
        ]
        probability_uppers = [
            float(state.probability_upper_bound if state.probability_upper_bound is not None else state.probability)
            for state in self.uncertainty_states
        ]
        if sum(probability_lowers) > 1.0 + 1e-8:
            raise ValueError("probability lower bounds must sum to at most one")
        if sum(probability_uppers) < 1.0 - 1e-8:
            raise ValueError("probability upper bounds must sum to at least one")

        for segment in self.segments:
            if len(segment.maintenance_unavailable_owned_units_by_day) != self.horizon_days:
                raise ValueError(f"{segment.segment_id}: maintenance array must equal horizon_days")
            if segment.max_new_purchase_units and segment.purchase_lead_days >= self.horizon_days:
                raise ValueError(f"{segment.segment_id}: procurement lead time must be shorter than horizon")
            available_life = self.horizon_days - segment.purchase_lead_days
            if segment.max_new_purchase_units and segment.useful_life_days < available_life:
                raise ValueError(f"{segment.segment_id}: useful life must cover the post-arrival planning horizon")
            if (segment.terminal_residual_value_per_new_unit_toman
                    > segment.acquisition_cost_per_unit_toman + 1e-9):
                raise ValueError("terminal residual value cannot exceed acquisition cost")
            for day, unavailable in enumerate(segment.maintenance_unavailable_owned_units_by_day, start=1):
                fleet_upper = segment.initial_owned_units
                if day > segment.purchase_lead_days:
                    fleet_upper += segment.max_new_purchase_units
                if unavailable > fleet_upper:
                    raise ValueError(
                        f"{segment.segment_id}: maintenance-unavailable units exceed possible owned fleet on day {day}"
                    )
                if day <= segment.purchase_lead_days and unavailable > segment.initial_owned_units:
                    raise ValueError(
                        f"{segment.segment_id}: maintenance exceeds pre-procurement owned fleet on day {day}"
                    )

        for state in self.uncertainty_states:
            capacity_ids = [row.segment_id for row in state.third_party_capacity]
            if len(capacity_ids) != len(set(capacity_ids)):
                raise ValueError(f"{state.state_id}: duplicate third-party capacity segment")
            if set(capacity_ids) != set(segment_ids):
                raise ValueError(f"{state.state_id}: capacity rows must cover every segment exactly once")
            for row in state.third_party_capacity:
                if row.segment_id not in segment_map:
                    raise ValueError(f"{state.state_id}: unknown segment {row.segment_id}")
                if len(row.available_units_by_day) != self.horizon_days:
                    raise ValueError(f"{state.state_id}/{row.segment_id}: capacity array must equal horizon_days")
            cohort_ids = [cohort.cohort_id for cohort in state.demand_cohorts]
            if len(cohort_ids) != len(set(cohort_ids)):
                raise ValueError(f"{state.state_id}: cohort_id values must be unique within a state")
            for cohort in state.demand_cohorts:
                if cohort.segment_id not in segment_map:
                    raise ValueError(f"{state.state_id}/{cohort.cohort_id}: unknown segment_id")
                if cohort.start_day > self.horizon_days:
                    raise ValueError(f"{state.state_id}/{cohort.cohort_id}: start_day exceeds horizon")
                if cohort.return_day_exclusive > self.horizon_days + 1:
                    raise ValueError(f"{state.state_id}/{cohort.cohort_id}: return day exceeds horizon + 1")
                if cohort.asset_release_day_exclusive > self.horizon_days + 1:
                    raise ValueError(f"{state.state_id}/{cohort.cohort_id}: asset release day exceeds horizon + 1")
        return self


class SourcingCohortAllocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state_id: str
    probability: PositiveFinite
    cohort_id: str
    segment_id: str
    channel: Literal["owned_listing", "third_party_listing"]
    demand_units: StrictInt = Field(gt=0)
    fulfilled_units: StrictInt = Field(ge=0)
    unmet_units: StrictInt = Field(ge=0)
    contribution_per_unit_toman: FiniteFloat
    discounted_contribution_toman: FiniteFloat

    @model_validator(mode="after")
    def reconcile_units(self):
        if self.fulfilled_units + self.unmet_units != self.demand_units:
            raise ValueError("fulfilled_units + unmet_units must equal demand_units")
        return self


class SourcingStateOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state_id: str
    probability: PositiveFinite
    probability_lower_bound: UnitInterval
    probability_upper_bound: UnitInterval
    worst_case_probability: UnitInterval
    scenario_npv_toman: FiniteFloat
    demand_units: StrictInt = Field(ge=0)
    fulfilled_units: StrictInt = Field(ge=0)
    unmet_units: StrictInt = Field(ge=0)
    fulfilled_owned_units: StrictInt = Field(ge=0)
    fulfilled_third_party_units: StrictInt = Field(ge=0)
    system_fulfilment_rate: UnitInterval
    meets_system_service_target: bool | None = None

    @model_validator(mode="after")
    def reconcile_units(self):
        if self.fulfilled_units + self.unmet_units != self.demand_units:
            raise ValueError("fulfilled_units + unmet_units must equal demand_units")
        if self.fulfilled_owned_units + self.fulfilled_third_party_units != self.fulfilled_units:
            raise ValueError("owned plus third-party fulfilled units must equal total fulfilled units")
        if not float(self.probability_lower_bound) - 1e-10 <= float(self.worst_case_probability) <= float(self.probability_upper_bound) + 1e-10:
            raise ValueError("worst-case probability must lie inside the supplied bounds")
        expected_service_rate = self.fulfilled_units / self.demand_units if self.demand_units else 1.0
        if abs(expected_service_rate - float(self.system_fulfilment_rate)) > 1e-8:
            raise ValueError("system fulfilment rate does not reconcile to fulfilled/demand units")
        if float(self.probability_lower_bound) > float(self.probability_upper_bound):
            raise ValueError("probability lower bound cannot exceed upper bound")
        return self


class SourcingSegmentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    segment_id: str
    initial_owned_units: StrictInt = Field(ge=0)
    recommended_new_purchase_units: StrictInt = Field(ge=0)
    capex_toman: NonNegativeFinite
    expected_owned_fulfilled_units: NonNegativeFinite
    expected_third_party_fulfilled_units: NonNegativeFinite
    expected_unmet_units: NonNegativeFinite


class SourcingDayBalance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state_id: str
    segment_id: str
    day: StrictInt
    owned_fleet_units: StrictInt = Field(ge=0)
    maintenance_unavailable_units: StrictInt = Field(ge=0)
    usable_owned_capacity: StrictInt = Field(ge=0)
    active_owned_rentals: StrictInt = Field(ge=0)
    third_party_capacity: StrictInt = Field(ge=0)
    active_third_party_rentals: StrictInt = Field(ge=0)

    @model_validator(mode="after")
    def validate_capacity_balance(self):
        if self.owned_fleet_units - self.maintenance_unavailable_units != self.usable_owned_capacity:
            raise ValueError("usable_owned_capacity must equal fleet less maintenance")
        if self.active_owned_rentals > self.usable_owned_capacity:
            raise ValueError("active owned rentals exceed usable owned capacity")
        if self.active_third_party_rentals > self.third_party_capacity:
            raise ValueError("active third-party rentals exceed supplier capacity")
        return self


class IntegratedSourcingPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["optimal", "feasible_limit", "infeasible", "time_limit_no_incumbent", "solver_error"]
    message: str
    objective_unit: Literal["worst_case_expected_npv_minus_nominal_cvar_shortfall_toman"] = (
        "worst_case_expected_npv_minus_nominal_cvar_shortfall_toman"
    )
    risk_adjusted_objective_toman: FiniteFloat | None
    expected_npv_toman: FiniteFloat | None
    robust_expected_npv_toman: FiniteFloat | None
    cvar_shortfall_toman: NonNegativeFinite | None
    risk_aversion_weight: NonNegativeFinite
    shortfall_target_npv_toman: FiniteFloat
    cvar_confidence_level: UnitInterval
    minimum_system_fulfilment_rate: UnitInterval | None
    chance_constraint_epsilon: UnitInterval | None
    nominal_service_violation_probability: UnitInterval | None
    conservative_service_violation_probability_bound: UnitInterval | None
    solver_gap: NonNegativeFinite | None
    baseline_status: str | None
    baseline_expected_npv_toman: FiniteFloat | None
    baseline_robust_expected_npv_toman: FiniteFloat | None
    incremental_expected_npv_from_purchases_toman: FiniteFloat | None
    segment_decisions: list[SourcingSegmentDecision]
    state_outcomes: list[SourcingStateOutcome]
    cohort_allocations: list[SourcingCohortAllocation]
    day_balances: list[SourcingDayBalance]
    data_provenance: Literal["synthetic", "observed", "mixed"]
    data_provenance_note: str
    run_metadata: ModelRunMetadata

    @model_validator(mode="after")
    def reconcile_objective(self):
        if self.status in {"optimal", "feasible_limit"}:
            if (self.expected_npv_toman is None or self.robust_expected_npv_toman is None
                    or self.cvar_shortfall_toman is None):
                raise ValueError("feasible result must include nominal/robust NPV and CVaR shortfall")
            if self.risk_adjusted_objective_toman is None:
                raise ValueError("feasible result must include risk-adjusted objective")
            if not self.state_outcomes:
                raise ValueError("feasible result must include scenario outcomes")
            if abs(sum(row.probability for row in self.state_outcomes) - 1.0) > 1e-8:
                raise ValueError("state outcome probabilities must sum to 1")
            expected = sum(row.probability * row.scenario_npv_toman for row in self.state_outcomes)
            if abs(expected - self.expected_npv_toman) > 1e-5:
                raise ValueError("expected NPV does not reconcile to scenario outcomes")
            worst_case_expected = sum(
                row.worst_case_probability * row.scenario_npv_toman for row in self.state_outcomes
            )
            if abs(worst_case_expected - self.robust_expected_npv_toman) > 1e-5:
                raise ValueError("robust expected NPV does not reconcile to worst-case state probabilities")
            if abs(sum(row.worst_case_probability for row in self.state_outcomes) - 1.0) > 1e-8:
                raise ValueError("worst-case state probabilities must sum to 1")
            for row in self.state_outcomes:
                if not float(row.probability_lower_bound) - 1e-10 <= float(row.probability) <= float(row.probability_upper_bound) + 1e-10:
                    raise ValueError("nominal state probability must lie inside its reported interval")
            target_obj = worst_case_expected - self.risk_aversion_weight * self.cvar_shortfall_toman
            if abs(target_obj - self.risk_adjusted_objective_toman) > 1e-5:
                raise ValueError("robust risk-adjusted objective does not reconcile")
            if self.chance_constraint_epsilon is not None:
                if self.minimum_system_fulfilment_rate is None:
                    raise ValueError("chance constraint result requires a system service target")
                failures = [
                    row for row in self.state_outcomes if row.meets_system_service_target is False
                ]
                nominal_failure = sum(row.probability for row in failures)
                conservative_failure = sum(row.probability_upper_bound for row in failures)
                if self.nominal_service_violation_probability is None or self.conservative_service_violation_probability_bound is None:
                    raise ValueError("chance constraint result must include observed failure probability metrics")
                if abs(nominal_failure - self.nominal_service_violation_probability) > 1e-8:
                    raise ValueError("nominal service violation probability does not reconcile")
                if abs(conservative_failure - self.conservative_service_violation_probability_bound) > 1e-8:
                    raise ValueError("conservative service violation probability bound does not reconcile")
                if conservative_failure > self.chance_constraint_epsilon + 1e-8:
                    raise ValueError("reported solution violates the robust chance constraint")
        else:
            if any(value is not None for value in (
                self.risk_adjusted_objective_toman, self.expected_npv_toman,
                self.robust_expected_npv_toman, self.cvar_shortfall_toman
            )):
                raise ValueError("infeasible/no-incumbent result cannot expose objective values")
            if self.segment_decisions or self.state_outcomes or self.cohort_allocations or self.day_balances:
                raise ValueError("infeasible/no-incumbent result cannot expose decisions")
        return self

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def _highs_version() -> str:
    try:
        from scipy.optimize import _highspy
        core = _highspy._core
        version = f"{core.HIGHS_VERSION_MAJOR}.{core.HIGHS_VERSION_MINOR}.{core.HIGHS_VERSION_PATCH}"
        return f"SciPy {scipy.__version__}; HiGHS {version}"
    except (ImportError, AttributeError):
        return f"SciPy {scipy.__version__}; bundled HiGHS version not exposed"


def _weighted_cvar_shortfall(
    npvs: list[float], probabilities: list[float], target: float, confidence: float
) -> float:
    """Weighted upper-tail CVaR of max(0, target - scenario NPV)."""
    losses = [max(0.0, target - value) for value in npvs]
    ordered = sorted(zip(losses, probabilities), key=lambda item: item[0])
    cumulative = 0.0
    var = 0.0
    for loss, probability in ordered:
        cumulative += probability
        var = loss
        if cumulative + 1e-12 >= confidence:
            break
    return max(0.0, var + sum(p * max(0.0, loss - var) for loss, p in ordered) / (1.0 - confidence))


def _probability_intervals(model: IntegratedSourcingScenario) -> tuple[list[float], list[float]]:
    lower = [
        float(state.probability_lower_bound if state.probability_lower_bound is not None else state.probability)
        for state in model.uncertainty_states
    ]
    upper = [
        float(state.probability_upper_bound if state.probability_upper_bound is not None else state.probability)
        for state in model.uncertainty_states
    ]
    return lower, upper


def _worst_case_probability_distribution(
    npvs: list[float], lower: list[float], upper: list[float]
) -> list[float]:
    """Return the worst-case distribution over a box-simplex probability set.

    Probability mass starts at each lower bound and is assigned, up to each
    upper bound, to states in ascending NPV order. This greedy solution is
    exact for the finite interval-simplex ambiguity set.
    """
    if not (len(npvs) == len(lower) == len(upper)):
        raise ValueError("NPV and probability-bound arrays must have equal length")
    q = list(lower)
    remaining = 1.0 - sum(q)
    if remaining < -1e-8 or sum(upper) < 1.0 - 1e-8:
        raise ValueError("probability interval set is empty")
    for index in sorted(range(len(npvs)), key=lambda i: (npvs[i], i)):
        amount = min(max(0.0, remaining), max(0.0, upper[index] - lower[index]))
        q[index] += amount
        remaining -= amount
    if abs(remaining) > 1e-7:
        raise RuntimeError("could not allocate probability mass within the specified intervals")
    # Absorb floating-point residue without violating an interval.
    residue = 1.0 - sum(q)
    if abs(residue) > 1e-12:
        for index in range(len(q)):
            candidate = q[index] + residue
            if lower[index] - 1e-10 <= candidate <= upper[index] + 1e-10:
                q[index] = candidate
                break
    return q


def _solve_once(
    model: IntegratedSourcingScenario,
    *,
    force_no_purchase: bool,
    time_limit_seconds: float,
    mip_rel_gap: float,
    fixed_purchase_quantities: dict[str, int] | None = None,
) -> dict[str, Any]:
    segments = model.segments
    states = model.uncertainty_states
    seg_index = {segment.segment_id: i for i, segment in enumerate(segments)}
    state_cohort_offsets: dict[str, int] = {}
    all_cohorts: list[tuple[int, int, PortfolioDemandCohort]] = []
    next_idx = 0
    for w, state in enumerate(states):
        state_cohort_offsets[state.state_id] = next_idx
        for k, cohort in enumerate(state.demand_cohorts):
            all_cohorts.append((w, k, cohort))
            next_idx += 1
    n_x = len(all_cohorts)
    buy_start = n_x
    eta_idx = buy_start + len(segments)
    risk_enabled = float(model.risk_aversion_weight) > 0
    u_start = eta_idx + 1
    after_cvar = u_start + len(states) if risk_enabled else eta_idx
    probability_lower, probability_upper = _probability_intervals(model)
    probability_slack = [u - l for l, u in zip(probability_lower, probability_upper)]
    remaining_probability_mass = 1.0 - sum(probability_lower)
    robust_lambda_idx = after_cvar
    robust_w_start = robust_lambda_idx + 1
    after_robust = robust_w_start + len(states)
    chance_enabled = model.chance_constraint_epsilon is not None
    chance_fail_start = after_robust
    nvars = chance_fail_start + (len(states) if chance_enabled else 0)
    buy_idx = {s: buy_start + s for s in range(len(segments))}
    state_u_idx = {w: u_start + w for w in range(len(states))} if risk_enabled else {}
    robust_w_idx = {w: robust_w_start + w for w in range(len(states))}
    chance_fail_idx = {w: chance_fail_start + w for w in range(len(states))} if chance_enabled else {}

    c = np.zeros(nvars, dtype=float)
    lb = np.zeros(nvars, dtype=float)
    ub = np.full(nvars, np.inf, dtype=float)
    integrality = np.zeros(nvars, dtype=int)
    integrality[: n_x + len(segments)] = 1
    lb[robust_lambda_idx] = -np.inf
    for w in range(len(states)):
        lb[robust_w_idx[w]] = -np.inf
        ub[robust_w_idx[w]] = 0.0
    if chance_enabled:
        for w in range(len(states)):
            lb[chance_fail_idx[w]] = 0.0
            ub[chance_fail_idx[w]] = 1.0
            integrality[chance_fail_idx[w]] = 1
    if risk_enabled:
        c[eta_idx] = float(model.risk_aversion_weight)
        for w, state in enumerate(states):
            c[state_u_idx[w]] = (
                float(model.risk_aversion_weight) * float(state.probability)
                / (1.0 - float(model.cvar_confidence_level))
            )
    # Dual of the inner worst-case probability-distribution LP. The ambiguity
    # set is {q: sum(q)=1, lower<=q<=upper}; this maximizes the MILP objective
    # equal to the minimum expected NPV over all admissible q.
    c[robust_lambda_idx] = -remaining_probability_mass
    for w in range(len(states)):
        c[robust_w_idx[w]] = -probability_slack[w]

    margins: dict[int, dict[str, float]] = {}
    for index, (w, _k, cohort) in enumerate(all_cohorts):
        state = states[w]
        segment = segments[seg_index[cohort.segment_id]]
        margin = _unit_contribution(cohort, segment, float(model.payment_processor_fee_rate))
        margins[index] = margin
        c[index] = -probability_lower[w] * margin["contribution"] * _discount_factor(
            float(model.annual_discount_rate), cohort.start_day - 1
        )
        lb[index] = ceil(float(cohort.minimum_fulfilment_rate) * cohort.demand_units - 1e-12)
        ub[index] = cohort.demand_units

    fixed_existing_pv = 0.0
    purchase_coefficients: dict[str, float] = {}
    if fixed_purchase_quantities is not None:
        expected_ids = {segment.segment_id for segment in segments}
        if set(fixed_purchase_quantities) != expected_ids:
            raise ValueError("fixed purchase quantities must cover every segment exactly once")
        if force_no_purchase:
            raise ValueError("fixed purchases cannot be combined with the no-purchase baseline")
        for sid, value in fixed_purchase_quantities.items():
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"fixed purchase quantity for {sid} must be a non-negative integer")
        fixed_capex = sum(
            fixed_purchase_quantities[segment.segment_id] * float(segment.acquisition_cost_per_unit_toman)
            for segment in segments
        )
        if fixed_capex > float(model.capital_budget_toman) + 1e-8:
            raise ValueError("fixed purchase quantities exceed the shared capital budget")
        for segment in segments:
            if fixed_purchase_quantities[segment.segment_id] > segment.max_new_purchase_units:
                raise ValueError(f"fixed purchase quantity exceeds maximum for {segment.segment_id}")

    for s, segment in enumerate(segments):
        new_fixed_pv_per_unit = 0.0
        for day in range(1, model.horizon_days + 1):
            df = _discount_factor(float(model.annual_discount_rate), day - 1)
            fixed = float(segment.fixed_owned_cost_per_unit_per_day_toman)
            fixed_existing_pv += segment.initial_owned_units * fixed * df
            if day > segment.purchase_lead_days:
                new_fixed_pv_per_unit += fixed * df
        residual_pv = float(segment.terminal_residual_value_per_new_unit_toman) * _discount_factor(
            float(model.annual_discount_rate), model.horizon_days
        )
        coeff = float(segment.acquisition_cost_per_unit_toman) + new_fixed_pv_per_unit - residual_pv
        purchase_coefficients[segment.segment_id] = coeff
        c[buy_idx[s]] = sum(probability_lower) * coeff
        if force_no_purchase:
            ub[buy_idx[s]] = 0
        elif fixed_purchase_quantities is not None:
            fixed_value = fixed_purchase_quantities[segment.segment_id]
            lb[buy_idx[s]] = fixed_value
            ub[buy_idx[s]] = fixed_value
        else:
            ub[buy_idx[s]] = segment.max_new_purchase_units

    rows: list[dict[int, float]] = []
    lower: list[float] = []
    upper: list[float] = []
    # Scenario-specific owned and third-party daily capacities.
    lookup = {(w, k): i for i, (w, k, _cohort) in enumerate(all_cohorts)}
    for w, state in enumerate(states):
        capacity_map = {row.segment_id: row.available_units_by_day for row in state.third_party_capacity}
        for s, segment in enumerate(segments):
            for day in range(1, model.horizon_days + 1):
                owned_row: dict[int, float] = {}
                third_row: dict[int, float] = {}
                for k, cohort in enumerate(state.demand_cohorts):
                    if cohort.segment_id != segment.segment_id:
                        continue
                    if cohort.start_day <= day < cohort.asset_release_day_exclusive:
                        idx = lookup[(w, k)]
                        (owned_row if cohort.channel == "owned_listing" else third_row)[idx] = 1.0
                rhs_owned = segment.initial_owned_units - segment.maintenance_unavailable_owned_units_by_day[day - 1]
                if day > segment.purchase_lead_days:
                    owned_row[buy_idx[s]] = -1.0
                rows.append(owned_row); lower.append(-np.inf); upper.append(float(rhs_owned))
                rows.append(third_row); lower.append(-np.inf)
                upper.append(float(capacity_map[segment.segment_id][day - 1]))

    budget_row = {
        buy_idx[s]: float(segment.acquisition_cost_per_unit_toman)
        for s, segment in enumerate(segments)
    }
    rows.append(budget_row); lower.append(-np.inf); upper.append(float(model.capital_budget_toman))

    # Dual constraints w_ω <= NPV_ω - lambda for the interval-simplex
    # worst-case expected NPV. NPV_ω includes the existing-fleet cost constant.
    for w, state in enumerate(states):
        row: dict[int, float] = {robust_w_idx[w]: 1.0, robust_lambda_idx: 1.0}
        for index, (ww, _k, cohort) in enumerate(all_cohorts):
            if ww == w:
                row[index] = -margins[index]["contribution"] * _discount_factor(
                    float(model.annual_discount_rate), cohort.start_day - 1
                )
        for s, segment in enumerate(segments):
            row[buy_idx[s]] = purchase_coefficients[segment.segment_id]
        rows.append(row)
        lower.append(-np.inf)
        upper.append(-fixed_existing_pv)

    if risk_enabled:
        # u_ω + eta + NPV_ω >= target. NPV_ω is expressed without its
        # scenario-invariant existing-fleet fixed-cost constant in the row.
        for w, state in enumerate(states):
            row = {eta_idx: 1.0, state_u_idx[w]: 1.0}
            for index, (ww, _k, cohort) in enumerate(all_cohorts):
                if ww == w:
                    row[index] = margins[index]["contribution"] * _discount_factor(
                        float(model.annual_discount_rate), cohort.start_day - 1
                    )
            for s, segment in enumerate(segments):
                row[buy_idx[s]] = -purchase_coefficients[segment.segment_id]
            rows.append(row)
            lower.append(float(model.shortfall_target_npv_toman) + fixed_existing_pv)
            upper.append(np.inf)

    if chance_enabled:
        rate = float(model.minimum_system_fulfilment_rate)
        for w, state in enumerate(states):
            state_indices = [i for i, (ww, _k, _cohort) in enumerate(all_cohorts) if ww == w]
            total_demand = sum(cohort.demand_units for ww, _k, cohort in all_cohorts if ww == w)
            required_units = ceil(rate * total_demand - 1e-12)
            fail_idx = chance_fail_idx[w]
            if total_demand == 0 or required_units == 0:
                ub[fail_idx] = 0.0
                continue
            # fail=0 => aggregate service floor is met; fail=1 => it is missed.
            lower_row = {idx: 1.0 for idx in state_indices}
            lower_row[fail_idx] = float(total_demand)
            rows.append(lower_row)
            lower.append(float(required_units))
            upper.append(np.inf)

            upper_row = {idx: 1.0 for idx in state_indices}
            upper_row[fail_idx] = float(total_demand - required_units + 1)
            rows.append(upper_row)
            lower.append(-np.inf)
            upper.append(float(total_demand))

        # Conservative but valid robust chance bound: since q_ω <= upper_ω,
        # sum(upper_ω * fail_ω) <= epsilon guarantees the failure probability
        # is at most epsilon for every distribution in the ambiguity set.
        chance_row = {
            chance_fail_idx[w]: probability_upper[w] for w in range(len(states))
        }
        rows.append(chance_row)
        lower.append(-np.inf)
        upper.append(float(model.chance_constraint_epsilon))

    A = lil_matrix((len(rows), nvars), dtype=float)
    for r, coefficients in enumerate(rows):
        for col, value in coefficients.items():
            A[r, col] = value
    result = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(A.tocsr(), np.asarray(lower), np.asarray(upper)),
        options={"time_limit": time_limit_seconds, "mip_rel_gap": mip_rel_gap},
    )

    if result.status == 0 and result.x is not None:
        status = "optimal"
    elif result.x is not None:
        status = "feasible_limit"
    elif result.status == 2:
        status = "infeasible"
    elif result.status == 1:
        status = "time_limit_no_incumbent"
    else:
        status = "solver_error"
    if result.x is None:
        return {"status": status, "message": str(result.message), "x": None, "buys": None,
                "gap": getattr(result, "mip_gap", None), "fixed_existing_pv": fixed_existing_pv,
                "purchase_coefficients": purchase_coefficients}

    raw = result.x
    x_values = [int(round(raw[i])) for i in range(n_x)]
    buys = [int(round(raw[buy_idx[s]])) for s in range(len(segments))]

    state_outcomes: list[dict[str, Any]] = []
    allocations: list[dict[str, Any]] = []
    balances: list[dict[str, Any]] = []
    npvs: list[float] = []
    probabilities: list[float] = []
    expected_owned_by_seg = {segment.segment_id: 0.0 for segment in segments}
    expected_third_by_seg = {segment.segment_id: 0.0 for segment in segments}
    expected_unmet_by_seg = {segment.segment_id: 0.0 for segment in segments}

    for w, state in enumerate(states):
        probability = float(state.probability)
        probabilities.append(probability)
        state_start_idx = state_cohort_offsets[state.state_id]
        state_npv = -fixed_existing_pv - sum(
            purchase_coefficients[segment.segment_id] * buys[s]
            for s, segment in enumerate(segments)
        )
        demand_total = fulfilled_total = unmet_total = fulfilled_owned = fulfilled_third = 0
        for k, cohort in enumerate(state.demand_cohorts):
            idx = state_start_idx + k
            fulfilled = x_values[idx]
            unmet = cohort.demand_units - fulfilled
            margin = margins[idx]["contribution"]
            discounted = fulfilled * margin * _discount_factor(float(model.annual_discount_rate), cohort.start_day - 1)
            state_npv += discounted
            demand_total += cohort.demand_units
            fulfilled_total += fulfilled
            unmet_total += unmet
            if cohort.channel == "owned_listing":
                fulfilled_owned += fulfilled
                expected_owned_by_seg[cohort.segment_id] += probability * fulfilled
            else:
                fulfilled_third += fulfilled
                expected_third_by_seg[cohort.segment_id] += probability * fulfilled
            expected_unmet_by_seg[cohort.segment_id] += probability * unmet
            allocations.append({
                "state_id": state.state_id, "probability": probability,
                "cohort_id": cohort.cohort_id, "segment_id": cohort.segment_id,
                "channel": cohort.channel, "demand_units": cohort.demand_units,
                "fulfilled_units": fulfilled, "unmet_units": unmet,
                "contribution_per_unit_toman": margin,
                "discounted_contribution_toman": discounted,
            })
        npvs.append(state_npv)
        service_rate = fulfilled_total / demand_total if demand_total else 1.0
        service_target = model.minimum_system_fulfilment_rate
        state_outcomes.append({
            "state_id": state.state_id, "probability": probability,
            "probability_lower_bound": probability_lower[w],
            "probability_upper_bound": probability_upper[w],
            "worst_case_probability": 0.0,
            "scenario_npv_toman": state_npv, "demand_units": demand_total,
            "fulfilled_units": fulfilled_total, "unmet_units": unmet_total,
            "fulfilled_owned_units": fulfilled_owned,
            "fulfilled_third_party_units": fulfilled_third,
            "system_fulfilment_rate": service_rate,
            "meets_system_service_target": (
                None if service_target is None else service_rate + 1e-12 >= float(service_target)
            ),
        })

        capacity_map = {row.segment_id: row.available_units_by_day for row in state.third_party_capacity}
        for s, segment in enumerate(segments):
            for day in range(1, model.horizon_days + 1):
                fleet = segment.initial_owned_units + (buys[s] if day > segment.purchase_lead_days else 0)
                unavailable = segment.maintenance_unavailable_owned_units_by_day[day - 1]
                active_owned = sum(
                    x_values[state_start_idx + k] for k, cohort in enumerate(state.demand_cohorts)
                    if cohort.segment_id == segment.segment_id and cohort.channel == "owned_listing"
                    and cohort.start_day <= day < cohort.asset_release_day_exclusive
                )
                active_third = sum(
                    x_values[state_start_idx + k] for k, cohort in enumerate(state.demand_cohorts)
                    if cohort.segment_id == segment.segment_id and cohort.channel == "third_party_listing"
                    and cohort.start_day <= day < cohort.asset_release_day_exclusive
                )
                usable = fleet - unavailable
                if active_owned > usable:
                    raise RuntimeError(f"owned capacity violation in {state.state_id}/{segment.segment_id}/day {day}")
                third_capacity = capacity_map[segment.segment_id][day - 1]
                if active_third > third_capacity:
                    raise RuntimeError(f"third-party capacity violation in {state.state_id}/{segment.segment_id}/day {day}")
                balances.append({
                    "state_id": state.state_id, "segment_id": segment.segment_id, "day": day,
                    "owned_fleet_units": fleet, "maintenance_unavailable_units": unavailable,
                    "usable_owned_capacity": usable, "active_owned_rentals": active_owned,
                    "third_party_capacity": third_capacity, "active_third_party_rentals": active_third,
                })

    expected_npv = sum(p * value for p, value in zip(probabilities, npvs))
    worst_case_probabilities = _worst_case_probability_distribution(
        npvs, probability_lower, probability_upper
    )
    for row, worst_probability in zip(state_outcomes, worst_case_probabilities):
        row["worst_case_probability"] = worst_probability
    robust_expected_npv = sum(p * value for p, value in zip(worst_case_probabilities, npvs))
    cvar = _weighted_cvar_shortfall(
        npvs, probabilities, float(model.shortfall_target_npv_toman), float(model.cvar_confidence_level)
    )
    risk_adjusted = robust_expected_npv - float(model.risk_aversion_weight) * cvar
    nominal_service_violation_probability = None
    conservative_service_violation_probability_bound = None
    if model.chance_constraint_epsilon is not None:
        failed_indices = [
            i for i, row in enumerate(state_outcomes) if not row["meets_system_service_target"]
        ]
        nominal_service_violation_probability = sum(probabilities[i] for i in failed_indices)
        conservative_service_violation_probability_bound = sum(probability_upper[i] for i in failed_indices)
    segment_decisions = []
    for s, segment in enumerate(segments):
        capex = buys[s] * float(segment.acquisition_cost_per_unit_toman)
        segment_decisions.append({
            "segment_id": segment.segment_id,
            "initial_owned_units": segment.initial_owned_units,
            "recommended_new_purchase_units": buys[s],
            "capex_toman": capex,
            "expected_owned_fulfilled_units": expected_owned_by_seg[segment.segment_id],
            "expected_third_party_fulfilled_units": expected_third_by_seg[segment.segment_id],
            "expected_unmet_units": expected_unmet_by_seg[segment.segment_id],
        })
    return {
        "status": status, "message": str(result.message),
        "x": x_values, "buys": buys, "gap": getattr(result, "mip_gap", None),
        "fixed_existing_pv": fixed_existing_pv, "purchase_coefficients": purchase_coefficients,
        "expected_npv": expected_npv, "robust_expected_npv": robust_expected_npv,
        "worst_case_probabilities": worst_case_probabilities,
        "cvar": cvar, "risk_adjusted": risk_adjusted,
        "nominal_service_violation_probability": nominal_service_violation_probability,
        "conservative_service_violation_probability_bound": conservative_service_violation_probability_bound,
        "state_outcomes": state_outcomes, "allocations": allocations,
        "balances": balances, "segment_decisions": segment_decisions,
    }


def compare_nominal_and_robust_sourcing(
    scenario: IntegratedSourcingScenario | dict,
    *,
    reference_state_id: str | None = None,
    time_limit_seconds: float = 30.0,
    mip_rel_gap: float = 0.0,
) -> dict[str, Any]:
    """Solve the same joint states under nominal and interval-robust probabilities.

    This is a like-for-like comparison: both runs use identical state-specific
    demand, capacity, financial inputs, service constraints and recourse timing.
    Only the probability ambiguity set changes; the nominal run fixes every
    state probability to its supplied nominal value.
    """
    model = scenario if isinstance(scenario, IntegratedSourcingScenario) else IntegratedSourcingScenario.model_validate(scenario)
    nominal_payload = model.model_dump(mode="json")
    for state in nominal_payload["uncertainty_states"]:
        state["probability_lower_bound"] = state["probability"]
        state["probability_upper_bound"] = state["probability"]
    nominal_model = IntegratedSourcingScenario.model_validate(nominal_payload)
    nominal_plan = solve_integrated_sourcing(
        nominal_model, time_limit_seconds=time_limit_seconds, mip_rel_gap=mip_rel_gap
    )
    robust_plan = solve_integrated_sourcing(
        model, time_limit_seconds=time_limit_seconds, mip_rel_gap=mip_rel_gap
    )

    # Deterministic reference: optimize purchases against the highest-nominal-
    # probability state only, then evaluate those fixed purchases over every
    # original state. This is deliberately labelled a reference-state policy,
    # not an expected-value approximation.
    if reference_state_id is not None:
        matches = [state for state in model.uncertainty_states if state.state_id == reference_state_id]
        if not matches:
            raise ValueError(f"unknown deterministic reference state: {reference_state_id}")
        reference_state = matches[0]
    else:
        reference_state = max(
            model.uncertainty_states,
            key=lambda state: (float(state.probability), state.state_id),
        )
    reference_payload = model.model_dump(mode="json")
    reference_payload["uncertainty_states"] = [
        reference_state.model_dump(mode="json")
    ]
    reference_payload["uncertainty_states"][0]["probability"] = 1.0
    reference_payload["uncertainty_states"][0]["probability_lower_bound"] = 1.0
    reference_payload["uncertainty_states"][0]["probability_upper_bound"] = 1.0
    reference_payload["minimum_system_fulfilment_rate"] = None
    reference_payload["chance_constraint_epsilon"] = None
    reference_model = IntegratedSourcingScenario.model_validate(reference_payload)
    reference_plan = solve_integrated_sourcing(
        reference_model, time_limit_seconds=time_limit_seconds, mip_rel_gap=mip_rel_gap
    )
    reference_purchase_quantities = {
        row.segment_id: row.recommended_new_purchase_units for row in reference_plan.segment_decisions
    }
    reference_evaluation = None
    if reference_plan.status in {"optimal", "feasible_limit"}:
        reference_evaluation = solve_integrated_sourcing(
            model,
            time_limit_seconds=time_limit_seconds,
            mip_rel_gap=mip_rel_gap,
            fixed_purchase_quantities=reference_purchase_quantities,
        )
    deterministic_evaluation_plan = reference_evaluation.to_dict() if reference_evaluation is not None else None
    return {
        "comparison_type": "deterministic_reference_state_vs_nominal_stochastic_vs_interval_distributionally_robust",
        "deterministic_reference_state_id": reference_state.state_id,
        "deterministic_reference_policy_plan": reference_plan.to_dict(),
        "deterministic_reference_full_state_evaluation": deterministic_evaluation_plan,
        "deterministic_reference_full_state_expected_npv_toman": (
            deterministic_evaluation_plan["expected_npv_toman"] if deterministic_evaluation_plan else None
        ),
        "deterministic_reference_full_state_robust_expected_npv_toman": (
            deterministic_evaluation_plan["robust_expected_npv_toman"] if deterministic_evaluation_plan else None
        ),
        "nominal_plan": nominal_plan.to_dict(),
        "robust_plan": robust_plan.to_dict(),
        "purchase_decisions": {
            "nominal": {
                row.segment_id: row.recommended_new_purchase_units
                for row in nominal_plan.segment_decisions
            },
            "robust": {
                row.segment_id: row.recommended_new_purchase_units
                for row in robust_plan.segment_decisions
            },
            "deterministic_reference_state": reference_purchase_quantities,
        },
        "robust_minus_nominal_expected_npv_toman": (
            robust_plan.expected_npv_toman - nominal_plan.expected_npv_toman
            if robust_plan.expected_npv_toman is not None and nominal_plan.expected_npv_toman is not None
            else None
        ),
        "robust_minus_nominal_robust_objective_toman": (
            robust_plan.risk_adjusted_objective_toman - nominal_plan.risk_adjusted_objective_toman
            if robust_plan.risk_adjusted_objective_toman is not None and nominal_plan.risk_adjusted_objective_toman is not None
            else None
        ),
    }


def solve_integrated_sourcing(
    scenario: IntegratedSourcingScenario | dict,
    *,
    time_limit_seconds: float = 30.0,
    mip_rel_gap: float = 0.0,
    fixed_purchase_quantities: dict[str, int] | None = None,
) -> IntegratedSourcingPlan:
    """Maximize worst-case expected NPV over probability intervals minus nominal CVaR.

    The owned purchase quantities are first-stage decisions shared by every
    uncertainty state. Fulfilment quantities are state-contingent recourse
    decisions made after demand and supplier capacity are revealed. If no
    probability intervals are provided, each interval collapses to the nominal
    state probability and the expected-NPV component matches the 0.7 model.
    """
    if isinstance(time_limit_seconds, bool) or isinstance(mip_rel_gap, bool):
        raise ValueError("solver controls must be numeric, not Boolean")
    try:
        time_limit = float(time_limit_seconds)
        gap_target = float(mip_rel_gap)
    except (TypeError, ValueError) as exc:
        raise ValueError("solver controls must be numeric") from exc
    if not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("time_limit_seconds must be finite and positive")
    if not isfinite(gap_target) or gap_target < 0:
        raise ValueError("mip_rel_gap must be finite and non-negative")
    model = scenario if isinstance(scenario, IntegratedSourcingScenario) else IntegratedSourcingScenario.model_validate(scenario)

    optimized = _solve_once(
        model, force_no_purchase=False, time_limit_seconds=time_limit,
        mip_rel_gap=gap_target, fixed_purchase_quantities=fixed_purchase_quantities,
    )
    baseline = None
    if optimized["x"] is not None:
        baseline = _solve_once(model, force_no_purchase=True,
                               time_limit_seconds=time_limit, mip_rel_gap=gap_target)

    limitations = [
        "joint demand/supply state construction is analyst-supplied; probability intervals represent ambiguity around those states, not an automatically fitted joint distribution",
        "CVaR shortfall is evaluated under nominal probabilities while the expected-NPV component uses the worst-case distribution over the supplied interval-simplex ambiguity set",
        "the robust chance constraint uses the conservative sum of state upper probability bounds for states that miss the service target; it is valid but may be stricter than the exact worst-case failure probability",
        "recourse assumes the scenario is observed before fulfilment quantities are committed (perfect-information recourse)",
        "customer demand is already assigned to a specific listing channel; no substitution between listings or channels is allowed",
        "third-party capacity is aggregate and exogenous within each scenario; owner-level allocation and correlated owner failures are not modelled inside the MILP",
        "supplier prices, commission rates, and customer choice probabilities are inputs, not policy decision variables",
        "CVaR is applied to NPV shortfall relative to a supplied target; it is not a probability-of-default or capital-solvency measure",
        "pre-tax unlevered nominal cash-flow basis; no working capital, inflation, taxes, financing structure, or dated payment settlement",
        "existing owned-asset acquisition costs are sunk; new purchases occur at time zero and arrive after their lead days",
    ]
    assumptions = [
        f"data provenance is {model.data_provenance}: {model.data_provenance_note}",
        "one common owned-fleet purchase decision is made before uncertainty is revealed",
        "the selected listing channel is fixed in each demand cohort; no individual listing reassignment occurs",
        "asset capacity is occupied on [start_day, asset_release_day_exclusive)",
        "all financial transaction contributions occur at cohort start day; owned fixed costs occur at day start; residual value occurs at horizon end",
        "third-party capacity by segment and day is the net supply envelope for each joint state after applying the upstream supplier reliability assessment",
        "the same owned purchase and capital budget apply across all uncertainty states",
        "scenario recourse fulfilment is integer and scenario-specific after the state is observed",
    ]
    metadata = build_run_metadata(
        model_name=MODEL_NAME,
        model_version=MODEL_VERSION,
        input_contract_version=MODEL_VERSION,
        optimality_scope=(
            (
                "global_optimum_of_finite_scenario_recourse_given_fixed_first_stage_purchase_quantities_"
                "and_interval_simplex_probability_ambiguity"
                if fixed_purchase_quantities is not None else
                "global_optimum_of_finite_two_stage_distributionally_robust_integer_program_with_shared_first_stage_owned_purchases_"
                "scenario_specific_integer_fulfilment_recourses_and_interval_simplex_probability_ambiguity"
            ) if optimized["status"] == "optimal" else "no_global_optimality_claim"
        ),
        assumptions=assumptions,
        limitations=limitations,
        input_payload=model.model_dump(mode="json"),
        config_payload={
            "time_limit_seconds": time_limit,
            "mip_rel_gap": gap_target,
            "fixed_purchase_quantities": fixed_purchase_quantities,
        },
        solver_name="scipy.optimize.milp/HiGHS",
        solver_version=_highs_version(),
        termination_status=optimized["status"],
        solver_gap=optimized["gap"] if optimized["gap"] is not None else None,
        time_limit_seconds=time_limit,
    )

    if optimized["x"] is None:
        return IntegratedSourcingPlan(
            status=optimized["status"], message=optimized["message"],
            risk_adjusted_objective_toman=None, expected_npv_toman=None,
            robust_expected_npv_toman=None, cvar_shortfall_toman=None,
            risk_aversion_weight=model.risk_aversion_weight,
            shortfall_target_npv_toman=model.shortfall_target_npv_toman,
            cvar_confidence_level=model.cvar_confidence_level,
            minimum_system_fulfilment_rate=model.minimum_system_fulfilment_rate,
            chance_constraint_epsilon=model.chance_constraint_epsilon,
            nominal_service_violation_probability=None,
            conservative_service_violation_probability_bound=None,
            solver_gap=optimized["gap"], baseline_status=None, baseline_expected_npv_toman=None,
            baseline_robust_expected_npv_toman=None,
            incremental_expected_npv_from_purchases_toman=None,
            segment_decisions=[], state_outcomes=[], cohort_allocations=[], day_balances=[],
            data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
            run_metadata=metadata,
        )

    baseline_expected = baseline["expected_npv"] if baseline and baseline["x"] is not None else None
    baseline_robust_expected = baseline["robust_expected_npv"] if baseline and baseline["x"] is not None else None
    return IntegratedSourcingPlan(
        status=optimized["status"], message=optimized["message"],
        risk_adjusted_objective_toman=optimized["risk_adjusted"],
        expected_npv_toman=optimized["expected_npv"],
        robust_expected_npv_toman=optimized["robust_expected_npv"],
        cvar_shortfall_toman=optimized["cvar"],
        risk_aversion_weight=model.risk_aversion_weight,
        shortfall_target_npv_toman=model.shortfall_target_npv_toman,
        cvar_confidence_level=model.cvar_confidence_level,
        minimum_system_fulfilment_rate=model.minimum_system_fulfilment_rate,
        chance_constraint_epsilon=model.chance_constraint_epsilon,
        nominal_service_violation_probability=optimized["nominal_service_violation_probability"],
        conservative_service_violation_probability_bound=optimized["conservative_service_violation_probability_bound"],
        solver_gap=optimized["gap"],
        baseline_status=baseline["status"] if baseline else None,
        baseline_expected_npv_toman=baseline_expected,
        baseline_robust_expected_npv_toman=baseline_robust_expected,
        incremental_expected_npv_from_purchases_toman=(
            optimized["expected_npv"] - baseline_expected if baseline_expected is not None else None
        ),
        segment_decisions=optimized["segment_decisions"],
        state_outcomes=optimized["state_outcomes"],
        cohort_allocations=optimized["allocations"],
        day_balances=optimized["balances"],
        data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
        run_metadata=metadata,
    )
