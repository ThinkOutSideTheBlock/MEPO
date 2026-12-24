"""Risk-aware platform-owned asset capacity planning (MEPO 0.27).

The model chooses platform-controlled purchases/replacements and scenario-wise
service fulfillment. Asset failures and outsourced-service unavailability are
exogenous scenario inputs; contractor queues and repair execution are never
optimization variables.
"""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
from math import ceil, isfinite
from typing import Any, Literal

import numpy as np
import scipy
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata


class RiskCapacityContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class RiskCapacitySegment(RiskCapacityContract):
    segment_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    initial_owned_units: StrictInt = Field(ge=0)
    # Existing units retiring at the beginning of each planning period.
    existing_retirements_by_period: list[StrictInt]
    max_purchase_units_per_order: StrictInt = Field(ge=0)
    purchase_lead_periods: StrictInt = Field(ge=0)
    useful_life_periods: StrictInt = Field(gt=0)
    acquisition_cost_per_unit_toman: NonNegativeFinite
    terminal_residual_value_per_unit_toman: NonNegativeFinite = 0.0
    fixed_owned_cost_per_unit_period_toman: NonNegativeFinite = 0.0
    platform_contribution_per_fulfilled_unit_toman: NonNegativeFinite
    unmet_demand_penalty_per_unit_toman: PositiveFinite
    commitment_shortfall_penalty_per_unit_toman: PositiveFinite

    @field_validator("existing_retirements_by_period")
    @classmethod
    def retirements_must_be_nonnegative(cls, values):
        if any(value < 0 for value in values):
            raise ValueError("existing_retirements_by_period cannot contain negative values")
        return values

    @model_validator(mode="after")
    def validate_segment_economics(self):
        if sum(self.existing_retirements_by_period) > self.initial_owned_units:
            raise ValueError("existing retirements cannot exceed initial_owned_units")
        if self.max_purchase_units_per_order and self.acquisition_cost_per_unit_toman <= 0:
            raise ValueError("purchase candidates require positive acquisition cost")
        if self.terminal_residual_value_per_unit_toman > self.acquisition_cost_per_unit_toman + 1e-9:
            raise ValueError("terminal residual value cannot exceed acquisition cost")
        if self.commitment_shortfall_penalty_per_unit_toman <= (
            self.unmet_demand_penalty_per_unit_toman
            + self.platform_contribution_per_fulfilled_unit_toman
        ):
            raise ValueError(
                "commitment shortfall penalty must exceed unmet-demand penalty plus service contribution "
                "to preserve commitment priority"
            )
        return self


class RiskCapacityPeriodDemand(RiskCapacityContract):
    segment_id: str = Field(min_length=1)
    period: StrictInt = Field(ge=1)
    owned_demand_units: StrictInt = Field(ge=0)
    committed_rental_units: StrictInt = Field(ge=0)
    third_party_demand_units: StrictInt = Field(ge=0, default=0)
    third_party_capacity_units: StrictInt = Field(ge=0, default=0)


class RiskCapacityPeriodState(RiskCapacityContract):
    """Exogenous service state for the initial owned fleet in a segment-period.

    These unavailable-unit counts apply to the pre-horizon fleet. Newly
    purchased units are assumed available during the declared useful life;
    model that risk explicitly in a later scenario contract if required.
    """

    segment_id: str = Field(min_length=1)
    period: StrictInt = Field(ge=1)
    failed_owned_units: StrictInt = Field(ge=0)
    outsourced_service_unavailable_units: StrictInt = Field(ge=0)
    demand_multiplier: PositiveFinite = 1.0


class RiskCapacityUncertaintyScenario(RiskCapacityContract):
    scenario_id: str = Field(min_length=1)
    probability: PositiveFinite
    states: list[RiskCapacityPeriodState]


class RiskAwareCapacityScenario(RiskCapacityContract):
    scenario_id: str = Field(min_length=1)
    horizon_periods: StrictInt = Field(gt=0, le=365)
    capital_budget_toman: NonNegativeFinite
    annual_discount_rate: UnitInterval = 0.0
    periods_per_year: StrictInt = Field(default=1, ge=1)
    cvar_confidence_level: UnitInterval = 0.95
    risk_aversion_weight: NonNegativeFinite = 0.0
    data_provenance: Literal["observed", "mixed", "synthetic"]
    data_provenance_note: str = Field(min_length=1)
    service_calibration_reference: str | None = None
    reliability_calibration_reference: str | None = None
    segments: list[RiskCapacitySegment]
    period_demand: list[RiskCapacityPeriodDemand]
    uncertainty_scenarios: list[RiskCapacityUncertaintyScenario]
    solver_time_limit_seconds: PositiveFinite = 60.0
    solver_relative_gap: NonNegativeFinite = 0.0

    @model_validator(mode="after")
    def validate_scenario(self):
        if not self.segments:
            raise ValueError("at least one risk-capacity segment is required")
        segment_ids = [row.segment_id for row in self.segments]
        if len(segment_ids) != len(set(segment_ids)):
            raise ValueError("duplicate segment_id values")
        if not self.uncertainty_scenarios:
            raise ValueError("at least one uncertainty scenario is required")
        scenario_ids = [row.scenario_id for row in self.uncertainty_scenarios]
        if len(scenario_ids) != len(set(scenario_ids)):
            raise ValueError("duplicate uncertainty scenario IDs")
        probability_sum = sum(float(row.probability) for row in self.uncertainty_scenarios)
        if abs(probability_sum - 1.0) > 1e-8:
            raise ValueError("uncertainty scenario probabilities must sum to 1")

        expected_periods = {(segment_id, period) for segment_id in segment_ids for period in range(1, self.horizon_periods + 1)}
        demand_keys = [(row.segment_id, int(row.period)) for row in self.period_demand]
        if len(demand_keys) != len(set(demand_keys)):
            raise ValueError("duplicate segment-period demand rows")
        if set(demand_keys) != expected_periods:
            raise ValueError("period_demand must contain exactly one row for every segment and period")
        if any(row.period > self.horizon_periods or row.segment_id not in segment_ids for row in self.period_demand):
            raise ValueError("period_demand contains an unknown segment or out-of-horizon period")

        for segment in self.segments:
            if len(segment.existing_retirements_by_period) != self.horizon_periods:
                raise ValueError(f"{segment.segment_id}: retirement array must equal horizon_periods")

        for uncertainty in self.uncertainty_scenarios:
            keys = [(row.segment_id, int(row.period)) for row in uncertainty.states]
            if len(keys) != len(set(keys)):
                raise ValueError(f"{uncertainty.scenario_id}: duplicate segment-period states")
            if set(keys) != expected_periods:
                raise ValueError(
                    f"{uncertainty.scenario_id}: states must explicitly cover every segment and period"
                )
            states_by_key = {(row.segment_id, int(row.period)): row for row in uncertainty.states}
            for segment in self.segments:
                retired_to_date = 0
                for period, retired in enumerate(segment.existing_retirements_by_period, start=1):
                    retired_to_date += int(retired)
                    remaining_existing = max(0, int(segment.initial_owned_units) - retired_to_date)
                    state = states_by_key[(segment.segment_id, period)]
                    unavailable = int(state.failed_owned_units) + int(state.outsourced_service_unavailable_units)
                    if unavailable > remaining_existing:
                        raise ValueError(
                            f"{uncertainty.scenario_id}/{segment.segment_id}/period {period}: "
                            "failed and outsourced-service unavailable units exceed remaining initial owned units"
                        )
        if not 0.5 <= float(self.cvar_confidence_level) < 1.0:
            raise ValueError("cvar_confidence_level must be in [0.5, 1)")
        return self


class RiskCapacityPurchaseDecision(RiskCapacityContract):
    segment_id: str
    order_period: StrictInt = Field(ge=1)
    arrival_period: StrictInt = Field(ge=1)
    units: StrictInt = Field(ge=0)
    capex_toman: NonNegativeFinite
    discounted_capex_toman: NonNegativeFinite
    estimated_fixed_cost_toman: NonNegativeFinite
    discounted_fixed_cost_toman: NonNegativeFinite
    estimated_terminal_residual_value_toman: NonNegativeFinite
    discounted_terminal_residual_value_toman: NonNegativeFinite


class RiskCapacityScenarioOutcome(RiskCapacityContract):
    scenario_id: str
    probability: UnitInterval
    expected_demand_units: StrictInt = Field(ge=0)
    owned_fulfilled_units: StrictInt = Field(ge=0)
    owned_unmet_units: StrictInt = Field(ge=0)
    committed_units: StrictInt = Field(ge=0)
    committed_units_served: StrictInt = Field(ge=0)
    commitment_shortfall_units: StrictInt = Field(ge=0)
    third_party_demand_units: StrictInt = Field(ge=0)
    third_party_capacity_units: StrictInt = Field(ge=0)
    third_party_unmet_units: StrictInt = Field(ge=0)
    service_loss_toman: NonNegativeFinite
    discounted_service_loss_toman: NonNegativeFinite
    realized_contribution_toman: NonNegativeFinite
    discounted_contribution_toman: NonNegativeFinite


class RiskAwareCapacityPlan(RiskCapacityContract):
    status: Literal["optimal", "feasible_limit", "infeasible", "time_limit_no_incumbent", "solver_error"]
    message: str
    scenario_id: str
    objective_cost_toman: float | None
    expected_service_loss_toman: NonNegativeFinite | None
    expected_discounted_service_loss_toman: NonNegativeFinite | None
    expected_contribution_toman: NonNegativeFinite | None
    expected_discounted_contribution_toman: NonNegativeFinite | None
    total_purchase_capex_toman: NonNegativeFinite
    discounted_purchase_capex_toman: NonNegativeFinite
    total_fixed_owned_cost_toman: NonNegativeFinite
    discounted_fixed_owned_cost_toman: NonNegativeFinite
    estimated_terminal_residual_value_toman: NonNegativeFinite
    discounted_terminal_residual_value_toman: NonNegativeFinite
    expected_owned_fulfilled_units: NonNegativeFinite
    expected_owned_unmet_units: NonNegativeFinite
    expected_commitment_shortfall_units: NonNegativeFinite
    expected_third_party_unmet_units: NonNegativeFinite
    discounted_service_loss_var_toman: NonNegativeFinite | None
    discounted_service_loss_cvar_toman: NonNegativeFinite | None
    cvar_confidence_level: UnitInterval
    risk_aversion_weight: NonNegativeFinite
    purchase_decisions: list[RiskCapacityPurchaseDecision]
    scenario_outcomes: list[RiskCapacityScenarioOutcome]
    solver_gap: NonNegativeFinite | None
    input_sha256: str
    config_sha256: str
    data_provenance: Literal["observed", "mixed", "synthetic"]
    data_provenance_note: str
    calibration_references: list[str]
    assumptions: list[str]
    limitations: list[str]
    run_metadata: dict[str, Any]


def _hash(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return sha256(raw).hexdigest()


def _weighted_cvar(losses: list[tuple[float, float]], confidence: float) -> tuple[float, float]:
    """Return upper-tail VaR and CVaR for discrete scenario losses."""
    ordered = sorted(losses, key=lambda row: row[0])
    alpha = 1.0 - confidence
    cumulative = 0.0
    var = ordered[-1][0]
    for loss, probability in ordered:
        cumulative += probability
        if cumulative >= confidence - 1e-12:
            var = loss
            break
    tail_mass = alpha
    remaining = tail_mass
    tail_total = 0.0
    for loss, probability in reversed(ordered):
        take = min(probability, remaining)
        tail_total += loss * take
        remaining -= take
        if remaining <= 1e-12:
            break
    return var, (tail_total / tail_mass if tail_mass > 0 else var)


def solve_risk_aware_capacity(
    scenario: RiskAwareCapacityScenario | dict[str, Any],
) -> RiskAwareCapacityPlan:
    """Choose multi-period owned-asset purchases with scenario recourse and CVaR.

    Purchase quantities are first-stage decisions shared by all scenarios.
    Service fulfillment is scenario-specific recourse. Third-party capacity
    and contractor-service unavailability are exogenous inputs.
    """
    model = scenario if isinstance(scenario, RiskAwareCapacityScenario) else RiskAwareCapacityScenario.model_validate(scenario)
    segments = {row.segment_id: row for row in model.segments}
    demand = {(row.segment_id, int(row.period)): row for row in model.period_demand}
    risk_by_scenario = {
        row.scenario_id: {(state.segment_id, int(state.period)): state for state in row.states}
        for row in model.uncertainty_scenarios
    }
    scenarios = model.uncertainty_scenarios
    horizon = int(model.horizon_periods)
    segment_ids = sorted(segments)
    discount_rate = float(model.annual_discount_rate)
    periods_per_year = int(model.periods_per_year)

    def period_discount(period: int) -> float:
        return (1.0 + discount_rate) ** (-(period - 1) / periods_per_year)

    terminal_discount = (1.0 + discount_rate) ** (-horizon / periods_per_year)

    purchase_keys = [
        (segment_id, order_period)
        for segment_id in segment_ids
        for order_period in range(1, horizon + 1)
        if segments[segment_id].max_purchase_units_per_order > 0
    ]
    commitment_keys = [
        (uncertainty.scenario_id, segment_id, period)
        for uncertainty in scenarios
        for segment_id in segment_ids
        for period in range(1, horizon + 1)
    ]
    fulfilment_keys = list(commitment_keys)

    p_offset = 0
    c_offset = len(purchase_keys)
    f_offset = c_offset + len(commitment_keys)
    eta_idx = f_offset + len(fulfilment_keys)
    z_offset = eta_idx + 1
    nvars = z_offset + len(scenarios)

    p_idx = {key: p_offset + i for i, key in enumerate(purchase_keys)}
    c_idx = {key: c_offset + i for i, key in enumerate(commitment_keys)}
    f_idx = {key: f_offset + i for i, key in enumerate(fulfilment_keys)}
    z_idx = {row.scenario_id: z_offset + i for i, row in enumerate(scenarios)}

    objective = np.zeros(nvars, dtype=float)
    lower = np.zeros(nvars, dtype=float)
    upper = np.full(nvars, np.inf, dtype=float)
    integrality = np.zeros(nvars, dtype=int)
    rows: list[dict[int, float]] = []
    row_lb: list[float] = []
    row_ub: list[float] = []

    def add_row(coefficients: dict[int, float], lb: float = -np.inf, ub: float = np.inf) -> None:
        rows.append(coefficients)
        row_lb.append(lb)
        row_ub.append(ub)

    probability = {row.scenario_id: float(row.probability) for row in scenarios}
    alpha = float(model.cvar_confidence_level)
    risk_weight = float(model.risk_aversion_weight)
    # Rockafellar-Uryasev CVaR objective: eta is the VaR threshold and each
    # scenario excess z_s is probability-weighted in the upper-tail term.
    objective[eta_idx] = risk_weight

    # Purchase cost, carrying cost and residual value are all first-stage.
    for key in purchase_keys:
        segment_id, order_period = key
        segment = segments[segment_id]
        arrival = order_period + int(segment.purchase_lead_periods)
        active_periods = [
            period for period in range(1, horizon + 1)
            if arrival <= period < arrival + int(segment.useful_life_periods)
        ]
        fixed = sum(
            float(segment.fixed_owned_cost_per_unit_period_toman) * period_discount(period)
            for period in active_periods
        )
        residual = 0.0
        if active_periods and active_periods[-1] == horizon and arrival + int(segment.useful_life_periods) > horizon + 1:
            remaining = arrival + int(segment.useful_life_periods) - (horizon + 1)
            residual = float(segment.terminal_residual_value_per_unit_toman) * min(
                1.0, remaining / int(segment.useful_life_periods)
            )
        cost = (
            float(segment.acquisition_cost_per_unit_toman) * period_discount(order_period)
            + fixed - residual * terminal_discount
        )
        objective[p_idx[key]] = cost
        upper[p_idx[key]] = int(segment.max_purchase_units_per_order)
        integrality[p_idx[key]] = 1

    # Existing owned assets also carry a fixed period cost until retirement.
    existing_fixed_cost_total = 0.0
    existing_fixed_cost_nominal = 0.0
    for segment in model.segments:
        remaining_units = int(segment.initial_owned_units)
        for period, retiring_units in enumerate(segment.existing_retirements_by_period, start=1):
            remaining_units = max(0, remaining_units - int(retiring_units))
            fixed_amount = remaining_units * float(segment.fixed_owned_cost_per_unit_period_toman)
            existing_fixed_cost_nominal += fixed_amount
            existing_fixed_cost_total += fixed_amount * period_discount(period)

    # First-stage capital budget.
    capex_row: dict[int, float] = {}
    for key in purchase_keys:
        segment = segments[key[0]]
        capex_row[p_idx[key]] = float(segment.acquisition_cost_per_unit_toman)
    add_row(capex_row, ub=float(model.capital_budget_toman))

    # Scenario/segment/period recourse variables and capacity constraints.
    base_loss_by_scenario: dict[str, float] = defaultdict(float)
    expected_third_party_unmet = defaultdict(int)

    for uncertainty in scenarios:
        sid = uncertainty.scenario_id
        p_s = probability[sid]
        risk_row: dict[int, float] = {eta_idx: 1.0, z_idx[sid]: 1.0}
        objective[z_idx[sid]] = risk_weight * p_s / (1.0 - alpha)

        for segment_id in segment_ids:
            segment = segments[segment_id]
            retirements = segment.existing_retirements_by_period
            retired_to_date = 0
            for period in range(1, horizon + 1):
                key = (sid, segment_id, period)
                period_demand = demand[(segment_id, period)]
                state = risk_by_scenario[sid][(segment_id, period)]
                retired_to_date += int(retirements[period - 1])
                base_units = max(0, int(segment.initial_owned_units) - retired_to_date)
                outage = int(state.failed_owned_units) + int(state.outsourced_service_unavailable_units)
                available_existing = max(0, base_units - outage)

                active_purchase_indices: dict[int, float] = {}
                for order_period in range(1, period + 1):
                    key_purchase = (segment_id, order_period)
                    if key_purchase not in p_idx:
                        continue
                    arrival = order_period + int(segment.purchase_lead_periods)
                    expiry = arrival + int(segment.useful_life_periods)
                    if arrival <= period < expiry:
                        active_purchase_indices[p_idx[key_purchase]] = -1.0

                ckey = (sid, segment_id, period)
                cvar = c_idx[ckey]
                fvar = f_idx[ckey]
                integrality[cvar] = 1
                integrality[fvar] = 1
                upper[cvar] = int(period_demand.committed_rental_units)
                scenario_demand = int(ceil(int(period_demand.owned_demand_units) * float(state.demand_multiplier) - 1e-12))
                upper[fvar] = scenario_demand

                # Commitment priority is encoded by its larger per-unit penalty.
                cap_row = {cvar: 1.0, fvar: 1.0, **active_purchase_indices}
                add_row(cap_row, ub=float(available_existing))

                commit_penalty = float(segment.commitment_shortfall_penalty_per_unit_toman)
                demand_penalty = float(segment.unmet_demand_penalty_per_unit_toman)
                contribution = float(segment.platform_contribution_per_fulfilled_unit_toman)
                discount = period_discount(period)
                objective[cvar] = -p_s * discount * (commit_penalty + contribution)
                objective[fvar] = -p_s * discount * (demand_penalty + contribution)

                base_loss_by_scenario[sid] += discount * (
                    int(period_demand.committed_rental_units) * commit_penalty
                    + scenario_demand * demand_penalty
                )
                risk_row[cvar] = risk_row.get(cvar, 0.0) + discount * commit_penalty
                risk_row[fvar] = risk_row.get(fvar, 0.0) + discount * demand_penalty

                # Third-party listing capacity stays external and cannot be replaced
                # by owned inventory in this model.
                expected_third_party_unmet[sid] += max(
                    0,
                    int(period_demand.third_party_demand_units)
                    - int(period_demand.third_party_capacity_units),
                )

        add_row(risk_row, lb=base_loss_by_scenario[sid])

    matrix = lil_matrix((len(rows), nvars), dtype=float)
    for row_index, coefficients in enumerate(rows):
        for column, value in coefficients.items():
            matrix[row_index, column] = value

    result = milp(
        c=objective,
        integrality=integrality,
        bounds=Bounds(lower, upper),
        constraints=LinearConstraint(matrix.tocsr(), np.asarray(row_lb), np.asarray(row_ub)),
        options={
            "time_limit": float(model.solver_time_limit_seconds),
            "mip_rel_gap": float(model.solver_relative_gap),
            "presolve": True,
        },
    )

    raw_status = int(result.status)
    status_map = {0: "optimal", 1: "feasible_limit", 2: "infeasible", 3: "solver_error", 4: "solver_error"}
    status = status_map.get(raw_status, "solver_error")
    if result.x is None:
        status = "time_limit_no_incumbent" if raw_status == 1 else status
        metadata = build_run_metadata(
            model_name="risk_aware_asset_capacity_planning",
            optimality_scope="scenario-based multi-period owned-asset purchase and fulfillment MILP",
            assumptions=["scenario probabilities sum to one", "purchases are first-stage decisions shared across scenarios"],
            limitations=["no contractor scheduling or repair execution", "third-party capacity remains exogenous"],
            input_payload=model.model_dump(mode="json"),
            config_payload={"risk_aversion_weight": risk_weight, "cvar_confidence_level": alpha,
                            "annual_discount_rate": discount_rate, "periods_per_year": periods_per_year},
            solver_name="scipy.optimize.milp/HiGHS", solver_version=scipy.__version__,
            termination_status=status, time_limit_seconds=float(model.solver_time_limit_seconds),
            model_version="0.27.0",
        )
        return RiskAwareCapacityPlan(
            status=status, message=str(result.message), scenario_id=model.scenario_id,
            objective_cost_toman=None, expected_service_loss_toman=None,
            expected_discounted_service_loss_toman=None, expected_contribution_toman=None,
            expected_discounted_contribution_toman=None,
            total_purchase_capex_toman=0.0, discounted_purchase_capex_toman=0.0,
            total_fixed_owned_cost_toman=0.0, discounted_fixed_owned_cost_toman=0.0,
            estimated_terminal_residual_value_toman=0.0, discounted_terminal_residual_value_toman=0.0,
            expected_owned_fulfilled_units=0.0, expected_owned_unmet_units=0.0,
            expected_commitment_shortfall_units=0.0, expected_third_party_unmet_units=0.0,
            discounted_service_loss_var_toman=None, discounted_service_loss_cvar_toman=None,
            cvar_confidence_level=model.cvar_confidence_level, risk_aversion_weight=model.risk_aversion_weight,
            purchase_decisions=[], scenario_outcomes=[], solver_gap=None,
            input_sha256=_hash(model.model_dump(mode="json")),
            config_sha256=_hash({"risk_aversion_weight": risk_weight, "cvar_confidence_level": alpha,
                              "annual_discount_rate": discount_rate, "periods_per_year": periods_per_year}),
            data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
            calibration_references=[ref for ref in (model.service_calibration_reference, model.reliability_calibration_reference) if ref],
            assumptions=["shared first-stage purchases", "scenario-specific service recourse"],
            limitations=["no contractor scheduling, technician assignment, or queue optimization"],
            run_metadata=metadata,
        )

    values = np.asarray(result.x)
    purchase_decisions: list[RiskCapacityPurchaseDecision] = []
    capex_total = 0.0
    discounted_capex_total = 0.0
    fixed_total_nominal = 0.0
    fixed_total_discounted = 0.0
    terminal_residual_total = 0.0
    for key in purchase_keys:
        units = int(round(values[p_idx[key]]))
        if units <= 0:
            continue
        segment_id, order_period = key
        segment = segments[segment_id]
        arrival = order_period + int(segment.purchase_lead_periods)
        active_periods = [p for p in range(1, horizon + 1) if arrival <= p < arrival + int(segment.useful_life_periods)]
        capex = units * float(segment.acquisition_cost_per_unit_toman)
        fixed_nominal = units * float(segment.fixed_owned_cost_per_unit_period_toman) * len(active_periods)
        fixed_discounted = units * sum(
            float(segment.fixed_owned_cost_per_unit_period_toman) * period_discount(period)
            for period in active_periods
        )
        residual = 0.0
        if active_periods and active_periods[-1] == horizon:
            remaining = arrival + int(segment.useful_life_periods) - (horizon + 1)
            residual = units * float(segment.terminal_residual_value_per_unit_toman) * max(0.0, min(1.0, remaining / int(segment.useful_life_periods)))
        discounted_capex = capex * period_discount(order_period)
        discounted_residual = residual * terminal_discount
        capex_total += capex
        discounted_capex_total += discounted_capex
        fixed_total_nominal += fixed_nominal
        fixed_total_discounted += fixed_discounted
        terminal_residual_total += residual
        purchase_decisions.append(RiskCapacityPurchaseDecision(
            segment_id=segment_id, order_period=order_period, arrival_period=arrival,
            units=units, capex_toman=capex, discounted_capex_toman=discounted_capex,
            estimated_fixed_cost_toman=fixed_nominal,
            discounted_fixed_cost_toman=fixed_discounted,
            estimated_terminal_residual_value_toman=residual,
            discounted_terminal_residual_value_toman=discounted_residual,
        ))

    scenario_outcomes: list[RiskCapacityScenarioOutcome] = []
    loss_values: list[tuple[float, float]] = []
    expected_loss = 0.0
    expected_discounted_loss = 0.0
    expected_contribution = 0.0
    expected_discounted_contribution = 0.0
    expected_owned_fulfilled = 0.0
    expected_owned_unmet = 0.0
    expected_commitment_shortfall = 0.0
    expected_tp_unmet = 0.0

    for uncertainty in scenarios:
        sid = uncertainty.scenario_id
        p_s = probability[sid]
        owned_demand_total = 0
        committed_total = 0
        fulfilled_total = 0
        commitments_served_total = 0
        unmet_total = 0
        commit_shortfall_total = 0
        third_party_demand_total = 0
        third_party_capacity_total = 0
        third_party_unmet_total = 0
        scenario_loss = 0.0
        scenario_discounted_loss = 0.0
        scenario_contribution = 0.0
        scenario_discounted_contribution = 0.0

        risk_map = risk_by_scenario[sid]
        retired_to_date_by_segment = {segment_id: 0 for segment_id in segment_ids}
        for segment_id in segment_ids:
            segment = segments[segment_id]
            for period in range(1, horizon + 1):
                demand_row = demand[(segment_id, period)]
                state = risk_map[(segment_id, period)]
                retired_to_date_by_segment[segment_id] += int(segment.existing_retirements_by_period[period - 1])
                base_units = max(0, int(segment.initial_owned_units) - retired_to_date_by_segment[segment_id])
                active_bought = 0
                for decision in purchase_decisions:
                    if decision.segment_id == segment_id and decision.arrival_period <= period < decision.arrival_period + int(segment.useful_life_periods):
                        active_bought += int(decision.units)
                outage = int(state.failed_owned_units) + int(state.outsourced_service_unavailable_units)
                # Scenario outage units apply to the existing pre-horizon
                # fleet; purchased units are separate first-stage additions.
                capacity = max(0, base_units - outage) + active_bought
                ckey = (sid, segment_id, period)
                commitment_served = int(round(values[c_idx[ckey]]))
                fulfilled = int(round(values[f_idx[ckey]]))
                demand_units = int(ceil(int(demand_row.owned_demand_units) * float(state.demand_multiplier) - 1e-12))
                committed_units = int(demand_row.committed_rental_units)
                shortfall = committed_units - commitment_served
                unmet = demand_units - fulfilled
                tp_unmet = max(0, int(demand_row.third_party_demand_units) - int(demand_row.third_party_capacity_units))
                commit_penalty = float(segment.commitment_shortfall_penalty_per_unit_toman)
                demand_penalty = float(segment.unmet_demand_penalty_per_unit_toman)
                contribution = float(segment.platform_contribution_per_fulfilled_unit_toman)
                discount = period_discount(period)

                owned_demand_total += demand_units
                committed_total += committed_units
                fulfilled_total += fulfilled
                commitments_served_total += commitment_served
                unmet_total += unmet
                commit_shortfall_total += shortfall
                third_party_demand_total += int(demand_row.third_party_demand_units)
                third_party_capacity_total += int(demand_row.third_party_capacity_units)
                third_party_unmet_total += tp_unmet
                period_loss = shortfall * commit_penalty + unmet * demand_penalty
                period_contribution = (commitment_served + fulfilled) * contribution
                scenario_loss += period_loss
                scenario_discounted_loss += discount * period_loss
                scenario_contribution += period_contribution
                scenario_discounted_contribution += discount * period_contribution

        scenario_outcomes.append(RiskCapacityScenarioOutcome(
            scenario_id=sid, probability=p_s,
            expected_demand_units=owned_demand_total,
            owned_fulfilled_units=fulfilled_total, owned_unmet_units=unmet_total,
            committed_units=committed_total, committed_units_served=commitments_served_total,
            commitment_shortfall_units=commit_shortfall_total,
            third_party_demand_units=third_party_demand_total,
            third_party_capacity_units=third_party_capacity_total,
            third_party_unmet_units=third_party_unmet_total,
            service_loss_toman=scenario_loss,
            discounted_service_loss_toman=scenario_discounted_loss,
            realized_contribution_toman=scenario_contribution,
            discounted_contribution_toman=scenario_discounted_contribution,
        ))
        loss_values.append((scenario_discounted_loss, p_s))
        expected_loss += p_s * scenario_loss
        expected_discounted_loss += p_s * scenario_discounted_loss
        expected_contribution += p_s * scenario_contribution
        expected_discounted_contribution += p_s * scenario_discounted_contribution
        expected_owned_fulfilled += p_s * fulfilled_total
        expected_owned_unmet += p_s * unmet_total
        expected_commitment_shortfall += p_s * commit_shortfall_total
        expected_tp_unmet += p_s * third_party_unmet_total

    var, cvar = _weighted_cvar(loss_values, alpha)
    fixed_net_discounted = existing_fixed_cost_total + fixed_total_discounted - terminal_residual_total * terminal_discount
    # Reconstruct the solver objective, including scenario constants omitted from
    # the linear objective vector. Every cash amount is discounted to period 1.
    expected_net_objective = (
        discounted_capex_total + fixed_net_discounted
        + expected_discounted_loss - expected_discounted_contribution
        + risk_weight * cvar
    )
    metadata = build_run_metadata(
        model_name="risk_aware_asset_capacity_planning",
        optimality_scope="scenario-based multi-period owned-asset purchase/replacement MILP with scenario recourse and service-loss CVaR",
        assumptions=[
            "scenario probabilities sum to one and scenario states explicitly cover every segment-period",
            "new purchases are shared first-stage decisions across all uncertainty scenarios",
            "demand is rounded upward after applying each scenario multiplier",
            "existing asset retirements occur at the beginning of their declared period",
            "period cash flows are discounted to period 1 using annual_discount_rate and periods_per_year",
            "outsourced-service unavailable units and asset failures apply to the pre-horizon owned fleet as exogenous scenario inputs",
            "newly acquired units are assumed available during the planning horizon unless a later scenario contract explicitly models their outages",
            "third-party capacity remains exogenous and is not replaced with owned inventory",
        ],
        limitations=[
            "no contractor queue, technician, capacity, repair or dispatch decisions are optimized",
            "risk states must be constructed from empirical evidence or explicitly documented assumptions",
            "the MILP uses period-level aggregate units rather than named physical assets",
            "scenario recourse is perfect-information within each scenario and is not a nonanticipative multi-stage policy",
        ],
        input_payload=model.model_dump(mode="json"),
        config_payload={"risk_aversion_weight": risk_weight, "cvar_confidence_level": alpha,
                            "annual_discount_rate": discount_rate, "periods_per_year": periods_per_year},
        solver_name="scipy.optimize.milp/HiGHS", solver_version=f"SciPy {scipy.__version__}",
        termination_status=status, solver_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None,
        time_limit_seconds=float(model.solver_time_limit_seconds), model_version="0.27.0",
    )

    return RiskAwareCapacityPlan(
        status=status, message=str(result.message), scenario_id=model.scenario_id,
        objective_cost_toman=expected_net_objective,
        expected_service_loss_toman=expected_loss,
        expected_discounted_service_loss_toman=expected_discounted_loss,
        expected_contribution_toman=expected_contribution,
        expected_discounted_contribution_toman=expected_discounted_contribution,
        total_purchase_capex_toman=capex_total,
        discounted_purchase_capex_toman=discounted_capex_total,
        total_fixed_owned_cost_toman=existing_fixed_cost_nominal + fixed_total_nominal,
        discounted_fixed_owned_cost_toman=existing_fixed_cost_total + fixed_total_discounted,
        estimated_terminal_residual_value_toman=terminal_residual_total,
        discounted_terminal_residual_value_toman=terminal_residual_total * terminal_discount,
        expected_owned_fulfilled_units=expected_owned_fulfilled,
        expected_owned_unmet_units=expected_owned_unmet,
        expected_commitment_shortfall_units=expected_commitment_shortfall,
        expected_third_party_unmet_units=expected_tp_unmet,
        discounted_service_loss_var_toman=var, discounted_service_loss_cvar_toman=cvar,
        cvar_confidence_level=model.cvar_confidence_level,
        risk_aversion_weight=model.risk_aversion_weight,
        purchase_decisions=purchase_decisions, scenario_outcomes=scenario_outcomes,
        solver_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None,
        input_sha256=_hash(model.model_dump(mode="json")),
        config_sha256=_hash({"risk_aversion_weight": risk_weight, "cvar_confidence_level": alpha,
                              "annual_discount_rate": discount_rate, "periods_per_year": periods_per_year}),
        data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
        calibration_references=[ref for ref in (model.service_calibration_reference, model.reliability_calibration_reference) if ref],
        assumptions=[
            "purchase decisions are shared across all scenarios",
            "committed rentals receive higher shortfall penalty than discretionary demand",
            "third-party demand and capacity are reported separately",
        ],
        limitations=[
            "scenario recourse is perfect-information and does not establish a nonanticipative policy",
            "third-party supply is not substituted with owned assets",
            "newly acquired unit failure/outsourced-service shocks are not separately represented in this increment",
            "synthetic scenario inputs are software evidence only",
        ],
        run_metadata=metadata,
    )
