"""Deterministic multi-period inventory allocation model for MEPO 0.2.

Research scope: one equipment category, one location, finite horizon, known
rental demand and return periods, known exogenous arrivals/returns. This is an
analytical allocation model, not a booking, purchasing, or dispatch system.
"""
from __future__ import annotations

from math import isfinite
from typing import Any, Literal

import numpy as np
import scipy
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from mepo.schemas import ModelRunMetadata, NonNegativeFinite, PositiveFinite, build_run_metadata


class InventoryDemandCohort(BaseModel):
    """A group of interchangeable equipment units demanded over one rental interval.

    Rental occupancy is [start_period, return_period). The units return and
    become available at the beginning of ``return_period``.
    """
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    cohort_id: str = Field(min_length=1)
    demand_units: StrictInt = Field(gt=0)
    start_period: StrictInt = Field(ge=1)
    return_period: StrictInt = Field(ge=2)
    priority_weight: PositiveFinite


class InventoryScenario(BaseModel):
    """Canonical input for a single-category, single-location inventory model."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    scenario_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    horizon_periods: StrictInt = Field(gt=0)
    initial_available_units: StrictInt = Field(ge=0)
    # Values are indexed by period: list[0] is period 1.
    exogenous_arrivals_by_period: list[StrictInt]
    exogenous_returns_by_period: list[StrictInt]
    demand_cohorts: list[InventoryDemandCohort]

    @field_validator("exogenous_arrivals_by_period", "exogenous_returns_by_period")
    @classmethod
    def validate_nonnegative_integer_flows(cls, values):
        if any(value < 0 for value in values):
            raise ValueError("exogenous inventory flows must be non-negative integers")
        return values

    @model_validator(mode="after")
    def validate_horizon_and_cohorts(self):
        if len(self.exogenous_arrivals_by_period) != self.horizon_periods:
            raise ValueError("exogenous_arrivals_by_period length must equal horizon_periods")
        if len(self.exogenous_returns_by_period) != self.horizon_periods:
            raise ValueError("exogenous_returns_by_period length must equal horizon_periods")
        ids = [cohort.cohort_id for cohort in self.demand_cohorts]
        if len(ids) != len(set(ids)):
            raise ValueError("cohort_id values must be unique")
        for cohort in self.demand_cohorts:
            if cohort.start_period > self.horizon_periods:
                raise ValueError(f"cohort {cohort.cohort_id}: start_period exceeds horizon")
            if cohort.return_period <= cohort.start_period:
                raise ValueError(f"cohort {cohort.cohort_id}: return_period must be after start_period")
            if cohort.return_period > self.horizon_periods + 1:
                raise ValueError(f"cohort {cohort.cohort_id}: return_period cannot exceed horizon_periods + 1")
        return self


class AcceptedCohortResult(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    cohort_id: str = Field(min_length=1)
    demand_units: StrictInt = Field(gt=0)
    accepted_units: StrictInt = Field(ge=0)
    unmet_units: StrictInt = Field(ge=0)
    start_period: StrictInt = Field(ge=1)
    return_period_exclusive: StrictInt = Field(ge=2)
    priority_weight: PositiveFinite
    weighted_fulfilment: NonNegativeFinite

    @model_validator(mode="after")
    def validate_allocation(self):
        if self.accepted_units + self.unmet_units != self.demand_units:
            raise ValueError("accepted_units + unmet_units must equal demand_units")
        if self.accepted_units > self.demand_units:
            raise ValueError("accepted_units cannot exceed demand_units")
        if abs(self.weighted_fulfilment - self.accepted_units * self.priority_weight) > 1e-7:
            raise ValueError("weighted_fulfilment does not match accepted_units × priority_weight")
        if self.return_period_exclusive <= self.start_period:
            raise ValueError("return_period_exclusive must be after start_period")
        return self


class InventoryBalancePeriod(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    period: StrictInt = Field(ge=1)
    opening_inventory: StrictInt = Field(ge=0)
    exogenous_arrivals: StrictInt = Field(ge=0)
    exogenous_returns: StrictInt = Field(ge=0)
    returns_from_accepted_cohorts: StrictInt = Field(ge=0)
    accepted_rentals_started: StrictInt = Field(ge=0)
    closing_available_inventory: StrictInt = Field(ge=0)

    @model_validator(mode="after")
    def validate_balance(self):
        expected = (self.opening_inventory + self.exogenous_arrivals + self.exogenous_returns
                    + self.returns_from_accepted_cohorts - self.accepted_rentals_started)
        if expected != self.closing_available_inventory:
            raise ValueError("period closing inventory does not reconcile to inventory flows")
        return self


class InventoryPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    status: Literal["optimal", "feasible_limit", "infeasible", "time_limit_no_incumbent", "solver_error"]
    message: str
    objective_score: NonNegativeFinite | None
    objective_unit: Literal["weighted_fulfilled_demand_units"] = "weighted_fulfilled_demand_units"
    accepted_by_cohort: list[AcceptedCohortResult]
    inventory_balance: list[InventoryBalancePeriod]
    solver_gap: NonNegativeFinite | None
    run_metadata: ModelRunMetadata

    @model_validator(mode="after")
    def validate_result_status(self):
        if self.status in {"optimal", "feasible_limit"} and self.objective_score is None:
            raise ValueError("a feasible solver result must include objective_score")
        if self.status in {"infeasible", "time_limit_no_incumbent", "solver_error"}:
            if self.objective_score is not None:
                raise ValueError("a result without a feasible incumbent cannot include objective_score")
            if self.accepted_by_cohort or self.inventory_balance:
                raise ValueError("a result without a feasible incumbent must not expose allocation/balance decisions")
        else:
            if not self.inventory_balance:
                raise ValueError("a feasible inventory plan must include period balances")
            periods = [row.period for row in self.inventory_balance]
            if periods != list(range(1, len(periods) + 1)):
                raise ValueError("inventory balance periods must be contiguous and start at period 1")
            for previous, current in zip(self.inventory_balance, self.inventory_balance[1:]):
                if current.opening_inventory != previous.closing_available_inventory:
                    raise ValueError("each period opening inventory must equal the previous period closing inventory")
            allocated_score = sum(row.weighted_fulfilment for row in self.accepted_by_cohort)
            if abs(allocated_score - float(self.objective_score)) > 1e-6:
                raise ValueError("objective_score must equal the sum of cohort weighted fulfilment")
        return self

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def _highs_version() -> str:
    try:
        from scipy.optimize import _highspy
        core = _highspy._core
        v = f"{core.HIGHS_VERSION_MAJOR}.{core.HIGHS_VERSION_MINOR}.{core.HIGHS_VERSION_PATCH}"
        return f"SciPy {scipy.__version__}; HiGHS {v}"
    except (ImportError, AttributeError):
        return f"SciPy {scipy.__version__}; bundled HiGHS version not exposed"


def solve_deterministic_inventory(
    scenario: InventoryScenario | dict,
    *,
    time_limit_seconds: float = 30.0,
    mip_rel_gap: float = 0.0,
) -> InventoryPlan:
    """Maximize weighted fulfilled demand subject to multi-period stock balance.

    Returns (and reports) globally optimal only when the MILP solver terminates
    with an optimal status. Demand can be partially fulfilled in integer units.
    Exogenous arrivals and returns occur at the *beginning* of their listed
    period, before new demand cohorts start during that period.
    """
    if isinstance(time_limit_seconds, bool):
        raise ValueError("time_limit_seconds must be finite and positive")
    if isinstance(mip_rel_gap, bool):
        raise ValueError("mip_rel_gap must be finite and non-negative")
    try:
        time_limit_value = float(time_limit_seconds)
        mip_gap_value = float(mip_rel_gap)
    except (TypeError, ValueError) as exc:
        raise ValueError("time_limit_seconds and mip_rel_gap must be numeric") from exc
    if not isfinite(time_limit_value) or time_limit_value <= 0:
        raise ValueError("time_limit_seconds must be finite and positive")
    if not isfinite(mip_gap_value) or mip_gap_value < 0:
        raise ValueError("mip_rel_gap must be finite and non-negative")

    model = scenario if isinstance(scenario, InventoryScenario) else InventoryScenario.model_validate(scenario)
    data = model.model_dump(mode="json")
    T = model.horizon_periods
    cohorts = model.demand_cohorts
    K = len(cohorts)

    # Variables: x_k = fulfilled integer demand for cohort k; I_t = closing
    # available inventory after returns and cohort starts in period t.
    nvars = K + T
    if nvars == 0:
        nvars = T
    x_idx = {k: k for k in range(K)}
    inv_idx = {t: K + t - 1 for t in range(1, T + 1)}

    c = np.zeros(nvars, dtype=float)
    lb = np.zeros(nvars, dtype=float)
    ub = np.zeros(nvars, dtype=float)
    integrality = np.ones(nvars, dtype=int)

    for k, cohort in enumerate(cohorts):
        c[x_idx[k]] = -float(cohort.priority_weight)
        ub[x_idx[k]] = int(cohort.demand_units)
    max_inventory = (
        model.initial_available_units
        + sum(model.exogenous_arrivals_by_period)
        + sum(model.exogenous_returns_by_period)
        + sum(cohort.demand_units for cohort in cohorts)
    )
    for t in range(1, T + 1):
        ub[inv_idx[t]] = max_inventory

    # One equality per period:
    # I_t - I_(t-1) + starts_t - returns_from_new_rentals_t
    #     = exogenous_arrivals_t + exogenous_returns_t + opening_stock(if t=1)
    A = lil_matrix((T, nvars), dtype=float)
    rhs = np.zeros(T, dtype=float)
    for t in range(1, T + 1):
        A[t - 1, inv_idx[t]] = 1.0
        if t > 1:
            A[t - 1, inv_idx[t - 1]] = -1.0
        for k, cohort in enumerate(cohorts):
            if cohort.start_period == t:
                A[t - 1, x_idx[k]] += 1.0
            if cohort.return_period == t:
                A[t - 1, x_idx[k]] -= 1.0
        rhs[t - 1] = (
            model.exogenous_arrivals_by_period[t - 1]
            + model.exogenous_returns_by_period[t - 1]
            + (model.initial_available_units if t == 1 else 0)
        )

    constraints = LinearConstraint(A.tocsr(), rhs, rhs)
    result = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=constraints,
        options={"time_limit": time_limit_value, "mip_rel_gap": mip_gap_value},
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

    accepted: list[int] = []
    balance: list[dict[str, Any]] = []
    objective_score = None
    if result.x is not None:
        values = np.rint(result.x).astype(int)
        accepted = [int(values[x_idx[k]]) for k in range(K)]
        objective_score = float(sum(cohorts[k].priority_weight * accepted[k] for k in range(K)))
        previous_close = model.initial_available_units
        for t in range(1, T + 1):
            starts = sum(accepted[k] for k, cohort in enumerate(cohorts) if cohort.start_period == t)
            accepted_returns = sum(accepted[k] for k, cohort in enumerate(cohorts) if cohort.return_period == t)
            arrivals = model.exogenous_arrivals_by_period[t - 1]
            exogenous_returns = model.exogenous_returns_by_period[t - 1]
            closing = previous_close + arrivals + exogenous_returns + accepted_returns - starts
            if closing < 0:
                raise RuntimeError(f"Solver returned an inventory-infeasible plan in period {t}")
            balance.append({
                "period": t,
                "opening_inventory": int(previous_close),
                "exogenous_arrivals": int(arrivals),
                "exogenous_returns": int(exogenous_returns),
                "returns_from_accepted_cohorts": int(accepted_returns),
                "accepted_rentals_started": int(starts),
                "closing_available_inventory": int(closing),
            })
            previous_close = closing

    gap = getattr(result, "mip_gap", None)
    optimality_scope = (
        "global_milp_optimum_for_deterministic_integer_inventory_balance_model"
        if status == "optimal" else "no_global_optimality_claim"
    )
    metadata = build_run_metadata(
        model_name="deterministic_single_category_single_location_multi_period_inventory",
        model_version="0.2.0",
        input_contract_version="0.2.0",
        optimality_scope=optimality_scope,
        assumptions=[
            "single equipment category and single location",
            "finite deterministic planning horizon",
            "demand cohorts have known integer quantity, start period and exclusive return period",
            "exogenous arrivals and existing-rental returns occur at the beginning of each period",
            "accepted rental cohorts return at the beginning of their exclusive return period",
            "partial cohort fulfilment is allowed in integer asset units",
            "priority weights are management service scores, not money or clinical urgency",
            "no procurement, transfers, pricing, stochasticity, maintenance downtime or routing decisions",
        ],
        limitations=[
            "no empirical calibration is included; all example data are synthetic",
            "no asset-level heterogeneity within the modeled equipment category",
            "no storage capacity, lead-time decision or investment decision",
            "an optimal MILP result certifies this stated deterministic formulation only",
            "alternative optimal allocations may exist; no lexicographic tie-breaker is imposed",
        ],
        input_payload=data,
        config_payload={"time_limit_seconds": time_limit_value, "mip_rel_gap": mip_gap_value},
        solver_name="scipy.optimize.milp/HiGHS",
        solver_version=_highs_version(),
        termination_status=status,
        solver_gap=float(gap) if gap is not None and isfinite(float(gap)) else None,
        time_limit_seconds=time_limit_value,
    )

    accepted_rows = []
    if result.x is not None:
        for k, cohort in enumerate(cohorts):
            fulfilled = accepted[k]
            accepted_rows.append({
                "cohort_id": cohort.cohort_id,
                "demand_units": cohort.demand_units,
                "accepted_units": fulfilled,
                "unmet_units": cohort.demand_units - fulfilled,
                "start_period": cohort.start_period,
                "return_period_exclusive": cohort.return_period,
                "priority_weight": cohort.priority_weight,
                "weighted_fulfilment": cohort.priority_weight * fulfilled,
            })

    return InventoryPlan(
        status=status,
        message=str(result.message),
        objective_score=objective_score,
        accepted_by_cohort=accepted_rows,
        inventory_balance=balance,
        solver_gap=float(gap) if gap is not None and isfinite(float(gap)) else None,
        run_metadata=metadata,
    )
