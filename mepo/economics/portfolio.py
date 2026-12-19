"""Deterministic asset-portfolio economics for MEPO 0.3.1.

This is a strategic planning model, not a marketplace workflow or dispatch
system. Customer demand is already segmented by the listing channel selected
(or forecast to be selected) by customers. The model does not reassign a
third-party listing customer to a platform-owned asset.
"""
from __future__ import annotations

from math import ceil, floor, isfinite
from copy import deepcopy
from typing import Any, Literal

import numpy as np
import scipy
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from mepo.schemas import (
    ModelRunMetadata,
    FiniteFloat,
    NonNegativeFinite,
    PositiveFinite,
    UnitInterval,
    build_run_metadata,
)

MODEL_VERSION = "0.3.1"


class PortfolioSegment(BaseModel):
    """One equipment-category/location segment with homogeneous assets."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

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
    third_party_capacity_by_day: list[StrictInt]
    commission_rate: UnitInterval

    @field_validator("maintenance_unavailable_owned_units_by_day", "third_party_capacity_by_day")
    @classmethod
    def validate_nonnegative_daily_units(cls, values):
        if any(value < 0 for value in values):
            raise ValueError("daily capacity quantities must be non-negative integers")
        return values

    @model_validator(mode="after")
    def validate_asset_economics(self):
        if self.max_new_purchase_units > 0 and self.useful_life_days <= self.purchase_lead_days:
            raise ValueError("useful_life_days must exceed purchase_lead_days when purchases are allowed")
        if self.terminal_residual_value_per_new_unit_toman > self.acquisition_cost_per_unit_toman + 1e-9:
            raise ValueError("terminal residual value cannot exceed acquisition cost in 0.3.0")
        return self


class PortfolioDemandCohort(BaseModel):
    """A forecast demand cohort for a pre-selected listing channel.

    rental_amount_per_unit_toman is the full rental amount for one completed
    rental. For owned listings it is the platform's rate-card quote; for 3P
    listings it is the supplier's posted asking price. The model never changes
    a supplier's asking price.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    cohort_id: str = Field(min_length=1)
    segment_id: str = Field(min_length=1)
    channel: Literal["owned_listing", "third_party_listing"]
    demand_units: StrictInt = Field(gt=0)
    start_day: StrictInt = Field(ge=1)
    return_day_exclusive: StrictInt = Field(ge=2)
    asset_release_day_exclusive: StrictInt = Field(ge=2)
    rental_amount_per_unit_toman: NonNegativeFinite
    delivery_fee_collected_per_unit_toman: NonNegativeFinite
    logistics_cost_per_unit_toman: NonNegativeFinite
    platform_service_cost_per_unit_toman: NonNegativeFinite
    expected_risk_cost_per_unit_toman: NonNegativeFinite
    minimum_fulfilment_rate: UnitInterval = 0.0

    @model_validator(mode="after")
    def validate_period(self):
        if self.return_day_exclusive <= self.start_day:
            raise ValueError("return_day_exclusive must be later than start_day")
        if self.asset_release_day_exclusive < self.return_day_exclusive:
            raise ValueError("asset_release_day_exclusive cannot precede customer return")
        return self


class AssetPortfolioScenario(BaseModel):
    """Canonical deterministic planning input for a portfolio decision."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    scenario_id: str = Field(min_length=1)
    currency: Literal["TOMAN"] = "TOMAN"
    horizon_days: StrictInt = Field(gt=0)
    annual_discount_rate: UnitInterval
    capital_budget_toman: NonNegativeFinite
    payment_processor_fee_rate: UnitInterval
    delivery_fee_treatment: Literal["gross_principal", "net_pass_through"]
    data_provenance: Literal["synthetic", "observed", "mixed"]
    data_provenance_note: str = Field(min_length=1)
    segments: list[PortfolioSegment]
    demand_cohorts: list[PortfolioDemandCohort]

    @model_validator(mode="after")
    def validate_scenario(self):
        segment_ids = [s.segment_id for s in self.segments]
        if len(segment_ids) != len(set(segment_ids)):
            raise ValueError("segment_id values must be unique")
        if not segment_ids:
            raise ValueError("at least one segment is required")
        cohort_ids = [c.cohort_id for c in self.demand_cohorts]
        if len(cohort_ids) != len(set(cohort_ids)):
            raise ValueError("cohort_id values must be unique")
        segment_map = {s.segment_id: s for s in self.segments}
        for seg in self.segments:
            if len(seg.maintenance_unavailable_owned_units_by_day) != self.horizon_days:
                raise ValueError(f"{seg.segment_id}: maintenance array must equal horizon_days")
            if len(seg.third_party_capacity_by_day) != self.horizon_days:
                raise ValueError(f"{seg.segment_id}: third-party capacity array must equal horizon_days")
            if seg.max_new_purchase_units > 0 and seg.purchase_lead_days >= self.horizon_days:
                raise ValueError(f"{seg.segment_id}: purchase lead time exceeds useful planning horizon")
            if (seg.max_new_purchase_units > 0
                    and seg.useful_life_days < self.horizon_days - seg.purchase_lead_days):
                raise ValueError(
                    f"{seg.segment_id}: useful life must cover the modeled period after procurement arrival"
                )
            for day, unavailable in enumerate(seg.maintenance_unavailable_owned_units_by_day, start=1):
                available_fleet_upper = seg.initial_owned_units
                if day > seg.purchase_lead_days:
                    available_fleet_upper += seg.max_new_purchase_units
                if unavailable > available_fleet_upper:
                    raise ValueError(
                        f"{seg.segment_id}: maintenance unavailable units exceed possible owned fleet on day {day}"
                    )
        for cohort in self.demand_cohorts:
            if cohort.segment_id not in segment_map:
                raise ValueError(f"cohort {cohort.cohort_id}: unknown segment_id {cohort.segment_id}")
            if cohort.start_day > self.horizon_days:
                raise ValueError(f"cohort {cohort.cohort_id}: start_day exceeds horizon")
            if cohort.return_day_exclusive > self.horizon_days + 1:
                raise ValueError(f"cohort {cohort.cohort_id}: return day exceeds horizon + 1")
            if cohort.asset_release_day_exclusive > self.horizon_days + 1:
                raise ValueError(f"cohort {cohort.cohort_id}: asset release day exceeds horizon + 1")
            if cohort.channel == "third_party_listing" and cohort.rental_amount_per_unit_toman < 0:
                raise ValueError("third-party posted rental price must be non-negative")
        return self


class CohortPortfolioAllocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cohort_id: str
    segment_id: str
    channel: Literal["owned_listing", "third_party_listing"]
    demand_units: StrictInt
    accepted_units: StrictInt
    unmet_units: StrictInt
    start_day: StrictInt
    return_day_exclusive: StrictInt
    asset_release_day_exclusive: StrictInt
    rental_amount_per_unit_toman: NonNegativeFinite
    platform_contribution_per_unit_toman: FiniteFloat
    undiscounted_platform_contribution_toman: FiniteFloat
    discounted_platform_contribution_toman: FiniteFloat


class SegmentPortfolioDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    segment_id: str
    initial_owned_units: StrictInt
    recommended_new_purchase_units: StrictInt
    owned_units_available_after_procurement: StrictInt
    purchase_lead_days: StrictInt
    acquisition_capex_toman: NonNegativeFinite
    terminal_residual_value_toman: NonNegativeFinite
    fulfilled_owned_rental_units: StrictInt
    fulfilled_third_party_rental_units: StrictInt
    unserved_owned_listing_demand_units: StrictInt
    unserved_third_party_listing_demand_units: StrictInt
    optimized_segment_npv_toman: FiniteFloat
    baseline_segment_npv_no_purchase_toman: FiniteFloat | None = None
    incremental_npv_due_to_purchase_toman: FiniteFloat | None = None


class PortfolioDayBalance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: StrictInt
    segment_id: str
    owned_fleet_units: StrictInt
    maintenance_unavailable_units: StrictInt
    usable_owned_capacity: StrictInt
    active_owned_rentals: StrictInt
    owned_idle_capacity: StrictInt
    third_party_capacity: StrictInt
    active_third_party_rentals: StrictInt


class PortfolioFinancialSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owned_rental_revenue_toman: FiniteFloat
    third_party_rental_gmv_toman: FiniteFloat
    third_party_commission_revenue_toman: FiniteFloat
    third_party_supplier_remittance_toman: FiniteFloat
    delivery_fee_cash_collected_toman: FiniteFloat
    logistics_cost_toman: FiniteFloat
    payment_processor_cost_toman: FiniteFloat
    owned_service_cost_toman: FiniteFloat
    third_party_service_cost_toman: FiniteFloat
    expected_risk_cost_toman: FiniteFloat
    existing_owned_fixed_cost_toman: FiniteFloat
    new_owned_fixed_cost_toman: FiniteFloat
    acquisition_capex_toman: FiniteFloat
    terminal_residual_value_toman: FiniteFloat
    undiscounted_rental_transaction_contribution_before_fixed_asset_costs_and_capex_toman: FiniteFloat
    optimized_npv_toman: FiniteFloat
    baseline_npv_no_new_purchase_toman: FiniteFloat | None
    incremental_npv_from_new_purchases_toman: FiniteFloat | None
    delivery_fee_treatment: Literal["gross_principal", "net_pass_through"]
    delivery_fee_reported_revenue_toman: FiniteFloat
    delivery_fee_net_pass_through_result_toman: FiniteFloat
    contribution_measure: Literal["management_cash_contribution_not_external_revenue_recognition"] = (
        "management_cash_contribution_not_external_revenue_recognition"
    )
    npv_basis: Literal["pre_tax_unlevered_nominal_cashflow_before_working_capital"] = (
        "pre_tax_unlevered_nominal_cashflow_before_working_capital"
    )
    cashflow_timing_convention: Literal[
        "transaction_cashflows_at_cohort_start_capex_at_time_zero_daily_carry_at_day_start_residual_at_horizon_end"
    ] = (
        "transaction_cashflows_at_cohort_start_capex_at_time_zero_daily_carry_at_day_start_residual_at_horizon_end"
    )
    comparison_scope: Literal["conditional_on_supplied_prices_costs_demand_and_supply_capacity"] = (
        "conditional_on_supplied_prices_costs_demand_and_supply_capacity"
    )


class PortfolioCashflowEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    day_index: StrictInt = Field(ge=0)
    timing: Literal["time_zero", "day_start", "horizon_end"]
    owned_rental_revenue_toman: FiniteFloat
    third_party_commission_revenue_toman: FiniteFloat
    third_party_rental_cash_collected_toman: FiniteFloat
    third_party_supplier_remittance_toman: FiniteFloat
    delivery_fee_cash_collected_toman: FiniteFloat
    logistics_cost_toman: FiniteFloat
    payment_processor_cost_toman: FiniteFloat
    owned_service_cost_toman: FiniteFloat
    third_party_service_cost_toman: FiniteFloat
    expected_risk_cost_toman: FiniteFloat
    existing_owned_fixed_cost_toman: FiniteFloat
    new_owned_fixed_cost_toman: FiniteFloat
    acquisition_capex_toman: FiniteFloat
    terminal_residual_value_toman: FiniteFloat
    net_cash_flow_toman: FiniteFloat
    discount_factor: PositiveFinite
    discounted_net_cash_flow_toman: FiniteFloat


class AssetPortfolioPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["optimal", "feasible_limit", "infeasible", "time_limit_no_incumbent", "solver_error"]
    message: str
    objective_unit: Literal["discounted_toman_npv"] = "discounted_toman_npv"
    objective_npv_toman: FiniteFloat | None
    solver_gap: NonNegativeFinite | None
    segment_decisions: list[SegmentPortfolioDecision]
    cohort_allocations: list[CohortPortfolioAllocation]
    day_balances: list[PortfolioDayBalance]
    cashflow_events: list[PortfolioCashflowEvent]
    financial_summary: PortfolioFinancialSummary | None
    baseline_status: str | None
    baseline_message: str | None
    data_provenance: Literal["synthetic", "observed", "mixed"]
    data_provenance_note: str
    run_metadata: ModelRunMetadata

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def _discount_factor(annual_rate: float, day_index_zero_based: int) -> float:
    return 1.0 / ((1.0 + annual_rate) ** (day_index_zero_based / 365.0))


def _highs_version() -> str:
    try:
        from scipy.optimize import _highspy
        core = _highspy._core
        version = f"{core.HIGHS_VERSION_MAJOR}.{core.HIGHS_VERSION_MINOR}.{core.HIGHS_VERSION_PATCH}"
        return f"SciPy {scipy.__version__}; HiGHS {version}"
    except (ImportError, AttributeError):
        return f"SciPy {scipy.__version__}; bundled HiGHS version not exposed"


def _unit_contribution(cohort: PortfolioDemandCohort, segment: PortfolioSegment,
                       payment_rate: float) -> dict[str, float]:
    rent = float(cohort.rental_amount_per_unit_toman)
    delivery_fee = float(cohort.delivery_fee_collected_per_unit_toman)
    payment_base = rent + delivery_fee
    payment_cost = payment_rate * payment_base
    logistics = float(cohort.logistics_cost_per_unit_toman)
    service = float(cohort.platform_service_cost_per_unit_toman)
    risk = float(cohort.expected_risk_cost_per_unit_toman)
    if cohort.channel == "owned_listing":
        rental_revenue = rent
        commission = 0.0
        supplier_remittance = 0.0
        owned_service = service
        third_party_service = 0.0
    else:
        commission = float(segment.commission_rate) * rent
        rental_revenue = 0.0
        supplier_remittance = rent - commission
        owned_service = 0.0
        third_party_service = service
    contribution = rental_revenue + commission + delivery_fee - logistics - payment_cost - service - risk
    return {
        "rental_revenue": rental_revenue,
        "commission_revenue": commission,
        "supplier_remittance": supplier_remittance,
        "delivery_fee": delivery_fee,
        "logistics_cost": logistics,
        "payment_cost": payment_cost,
        "owned_service_cost": owned_service,
        "third_party_service_cost": third_party_service,
        "risk_cost": risk,
        "contribution": contribution,
    }


def _solve_model(model: AssetPortfolioScenario, *, force_no_purchase: bool,
                 time_limit_seconds: float, mip_rel_gap: float):
    segments = model.segments
    cohorts = model.demand_cohorts
    seg_index = {s.segment_id: i for i, s in enumerate(segments)}
    K, S, H = len(cohorts), len(segments), model.horizon_days
    nvars = K + S
    x_idx = {k: k for k in range(K)}
    buy_idx = {s: K + s for s in range(S)}

    c = np.zeros(nvars, dtype=float)
    lb = np.zeros(nvars, dtype=float)
    ub = np.zeros(nvars, dtype=float)
    integrality = np.ones(nvars, dtype=int)

    margins: list[dict[str, float]] = []
    for k, cohort in enumerate(cohorts):
        segment = segments[seg_index[cohort.segment_id]]
        margin = _unit_contribution(cohort, segment, float(model.payment_processor_fee_rate))
        margins.append(margin)
        c[x_idx[k]] = -margin["contribution"] * _discount_factor(
            float(model.annual_discount_rate), cohort.start_day - 1
        )
        lb[x_idx[k]] = ceil(float(cohort.minimum_fulfilment_rate) * cohort.demand_units - 1e-12)
        ub[x_idx[k]] = cohort.demand_units

    constant_existing_fixed_cost_pv = 0.0
    purchase_coefficients: dict[str, float] = {}
    for s, segment in enumerate(segments):
        fixed_cost_pv_per_new_unit = 0.0
        for day in range(1, H + 1):
            df = _discount_factor(float(model.annual_discount_rate), day - 1)
            daily_cost = float(segment.fixed_owned_cost_per_unit_per_day_toman)
            constant_existing_fixed_cost_pv += segment.initial_owned_units * daily_cost * df
            if day > segment.purchase_lead_days:
                fixed_cost_pv_per_new_unit += daily_cost * df
        salvage_pv = float(segment.terminal_residual_value_per_new_unit_toman) * _discount_factor(
            float(model.annual_discount_rate), H
        )
        purchase_coeff = float(segment.acquisition_cost_per_unit_toman) + fixed_cost_pv_per_new_unit - salvage_pv
        purchase_coefficients[segment.segment_id] = purchase_coeff
        c[buy_idx[s]] = purchase_coeff
        ub[buy_idx[s]] = 0 if force_no_purchase else segment.max_new_purchase_units

    # Linear constraints: owned occupancy, third-party aggregate capacity,
    # total capex budget. Purchases are a single time-zero decision.
    rows = []
    lower = []
    upper = []

    # Daily owned and third-party capacity constraints, by segment.
    for s, segment in enumerate(segments):
        for day in range(1, H + 1):
            owned_row = {}
            third_row = {}
            for k, cohort in enumerate(cohorts):
                if cohort.segment_id != segment.segment_id:
                    continue
                if cohort.start_day <= day < cohort.asset_release_day_exclusive:
                    if cohort.channel == "owned_listing":
                        owned_row[x_idx[k]] = 1.0
                    else:
                        third_row[x_idx[k]] = 1.0
            # Owned: active owned rentals <= initial stock + purchased units
            # arrived by day - maintenance units unavailable on that day.
            rhs_owned = segment.initial_owned_units - segment.maintenance_unavailable_owned_units_by_day[day - 1]
            if day > segment.purchase_lead_days:
                owned_row[buy_idx[s]] = -1.0
            rows.append(owned_row); lower.append(-np.inf); upper.append(float(rhs_owned))
            rows.append(third_row); lower.append(-np.inf)
            upper.append(float(segment.third_party_capacity_by_day[day - 1]))

    budget_row = {buy_idx[s]: float(segment.acquisition_cost_per_unit_toman)
                  for s, segment in enumerate(segments)}
    rows.append(budget_row); lower.append(-np.inf); upper.append(float(model.capital_budget_toman))

    A = lil_matrix((len(rows), nvars), dtype=float)
    for r, coeffs in enumerate(rows):
        for col, value in coeffs.items():
            A[r, col] = value
    constraints = LinearConstraint(A.tocsr(), np.asarray(lower), np.asarray(upper))
    result = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=constraints,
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
        return {"status": status, "message": str(result.message), "npv": None,
                "accepted": [], "buys": [], "balances": [], "financial": None,
                "gap": getattr(result, "mip_gap", None)}

    values = np.rint(result.x).astype(int)
    accepted = [int(values[x_idx[k]]) for k in range(K)]
    buys = [int(values[buy_idx[s]]) for s in range(S)]

    # Reconstruct the full management cash-flow ledger from decisions.
    financial = {
        "owned_rental_revenue_toman": 0.0,
        "third_party_rental_gmv_toman": 0.0,
        "third_party_commission_revenue_toman": 0.0,
        "third_party_supplier_remittance_toman": 0.0,
        "delivery_fee_cash_collected_toman": 0.0,
        "logistics_cost_toman": 0.0,
        "payment_processor_cost_toman": 0.0,
        "owned_service_cost_toman": 0.0,
        "third_party_service_cost_toman": 0.0,
        "expected_risk_cost_toman": 0.0,
        "existing_owned_fixed_cost_toman": 0.0,
        "new_owned_fixed_cost_toman": 0.0,
        "acquisition_capex_toman": 0.0,
        "terminal_residual_value_toman": 0.0,
        "undiscounted_rental_transaction_contribution_before_fixed_asset_costs_and_capex_toman": 0.0,
    }
    discounted_operating_contribution = 0.0
    cohort_rows: list[dict[str, Any]] = []
    for k, cohort in enumerate(cohorts):
        units = accepted[k]
        margin = margins[k]
        totals = {key: value * units for key, value in margin.items() if key != "contribution"}
        for key, value in totals.items():
            financial_key = {
                "rental_revenue": "owned_rental_revenue_toman",
                "commission_revenue": "third_party_commission_revenue_toman",
                "supplier_remittance": "third_party_supplier_remittance_toman",
                "delivery_fee": "delivery_fee_cash_collected_toman",
                "logistics_cost": "logistics_cost_toman",
                "payment_cost": "payment_processor_cost_toman",
                "owned_service_cost": "owned_service_cost_toman",
                "third_party_service_cost": "third_party_service_cost_toman",
                "risk_cost": "expected_risk_cost_toman",
            }[key]
            financial[financial_key] += value
        if cohort.channel == "third_party_listing":
            financial["third_party_rental_gmv_toman"] += cohort.rental_amount_per_unit_toman * units
        contribution = margin["contribution"] * units
        financial["undiscounted_rental_transaction_contribution_before_fixed_asset_costs_and_capex_toman"] += contribution
        discounted = contribution * _discount_factor(float(model.annual_discount_rate), cohort.start_day - 1)
        discounted_operating_contribution += discounted
        cohort_rows.append({
            "cohort_id": cohort.cohort_id,
            "segment_id": cohort.segment_id,
            "channel": cohort.channel,
            "demand_units": cohort.demand_units,
            "accepted_units": units,
            "unmet_units": cohort.demand_units - units,
            "start_day": cohort.start_day,
            "return_day_exclusive": cohort.return_day_exclusive,
            "asset_release_day_exclusive": cohort.asset_release_day_exclusive,
            "rental_amount_per_unit_toman": float(cohort.rental_amount_per_unit_toman),
            "platform_contribution_per_unit_toman": margin["contribution"],
            "undiscounted_platform_contribution_toman": contribution,
            "discounted_platform_contribution_toman": discounted,
        })

    capex = 0.0
    terminal_residual = 0.0
    fixed_cost_new = 0.0
    fixed_cost_existing = 0.0
    for s, segment in enumerate(segments):
        capex += buys[s] * float(segment.acquisition_cost_per_unit_toman)
        if buys[s] > 0:
            terminal_residual += buys[s] * float(segment.terminal_residual_value_per_new_unit_toman)
        for day in range(1, H + 1):
            daily_fixed = float(segment.fixed_owned_cost_per_unit_per_day_toman)
            df = _discount_factor(float(model.annual_discount_rate), day - 1)
            fixed_cost_existing += segment.initial_owned_units * daily_fixed
            if day > segment.purchase_lead_days:
                fixed_cost_new += buys[s] * daily_fixed
    financial["acquisition_capex_toman"] = capex
    financial["terminal_residual_value_toman"] = terminal_residual
    financial["existing_owned_fixed_cost_toman"] = fixed_cost_existing
    financial["new_owned_fixed_cost_toman"] = fixed_cost_new

    fixed_existing_pv = constant_existing_fixed_cost_pv
    fixed_new_pv = sum(
        buys[s] * float(segment.fixed_owned_cost_per_unit_per_day_toman)
        * sum(_discount_factor(float(model.annual_discount_rate), day - 1)
              for day in range(segment.purchase_lead_days + 1, H + 1))
        for s, segment in enumerate(segments)
    )
    salvage_pv = sum(
        buys[s] * float(segment.terminal_residual_value_per_new_unit_toman)
        * _discount_factor(float(model.annual_discount_rate), H)
        for s, segment in enumerate(segments)
    )
    npv = discounted_operating_contribution - fixed_existing_pv - fixed_new_pv - capex + salvage_pv

    # Segment-level NPV decomposition is additive because segments do not share
    # inventory or operating constraints in this 0.3.0 formulation (only the
    # global capex budget couples their purchase decisions).
    segment_npv_by_id: dict[str, float] = {}
    for s, segment in enumerate(segments):
        segment_operating_pv = sum(
            margins[k]["contribution"] * accepted[k]
            * _discount_factor(float(model.annual_discount_rate), cohorts[k].start_day - 1)
            for k in range(K) if cohorts[k].segment_id == segment.segment_id
        )
        segment_existing_fixed_pv = segment.initial_owned_units * segment.fixed_owned_cost_per_unit_per_day_toman * sum(
            _discount_factor(float(model.annual_discount_rate), day - 1) for day in range(1, H + 1)
        )
        segment_new_fixed_pv = buys[s] * segment.fixed_owned_cost_per_unit_per_day_toman * sum(
            _discount_factor(float(model.annual_discount_rate), day - 1)
            for day in range(segment.purchase_lead_days + 1, H + 1)
        )
        segment_capex = buys[s] * segment.acquisition_cost_per_unit_toman
        segment_salvage_pv = buys[s] * segment.terminal_residual_value_per_new_unit_toman * _discount_factor(
            float(model.annual_discount_rate), H
        )
        segment_npv_by_id[segment.segment_id] = float(
            segment_operating_pv - segment_existing_fixed_pv - segment_new_fixed_pv
            - segment_capex + segment_salvage_pv
        )
    if abs(sum(segment_npv_by_id.values()) - npv) > max(1e-5, abs(npv) * 1e-9):
        raise RuntimeError("segment-level NPV decomposition does not reconcile to total NPV")

    balances: list[dict[str, Any]] = []
    segment_decisions: list[dict[str, Any]] = []
    for s, segment in enumerate(segments):
        owned_accepted = sum(accepted[k] for k, coh in enumerate(cohorts)
                            if coh.segment_id == segment.segment_id and coh.channel == "owned_listing")
        third_accepted = sum(accepted[k] for k, coh in enumerate(cohorts)
                             if coh.segment_id == segment.segment_id and coh.channel == "third_party_listing")
        owned_demand = sum(coh.demand_units for coh in cohorts
                           if coh.segment_id == segment.segment_id and coh.channel == "owned_listing")
        third_demand = sum(coh.demand_units for coh in cohorts
                           if coh.segment_id == segment.segment_id and coh.channel == "third_party_listing")
        segment_decisions.append({
            "segment_id": segment.segment_id,
            "initial_owned_units": segment.initial_owned_units,
            "recommended_new_purchase_units": buys[s],
            "owned_units_available_after_procurement": segment.initial_owned_units + buys[s],
            "purchase_lead_days": segment.purchase_lead_days,
            "acquisition_capex_toman": buys[s] * segment.acquisition_cost_per_unit_toman,
            "terminal_residual_value_toman": buys[s] * segment.terminal_residual_value_per_new_unit_toman,
            "fulfilled_owned_rental_units": owned_accepted,
            "fulfilled_third_party_rental_units": third_accepted,
            "unserved_owned_listing_demand_units": owned_demand - owned_accepted,
            "unserved_third_party_listing_demand_units": third_demand - third_accepted,
            "optimized_segment_npv_toman": segment_npv_by_id[segment.segment_id],
            "baseline_segment_npv_no_purchase_toman": None,
            "incremental_npv_due_to_purchase_toman": None,
        })
        for day in range(1, H + 1):
            fleet = segment.initial_owned_units + (buys[s] if day > segment.purchase_lead_days else 0)
            maintenance = segment.maintenance_unavailable_owned_units_by_day[day - 1]
            usable = fleet - maintenance
            active_owned = sum(accepted[k] for k, coh in enumerate(cohorts)
                               if coh.segment_id == segment.segment_id and coh.channel == "owned_listing"
                               and coh.start_day <= day < coh.asset_release_day_exclusive)
            active_3p = sum(accepted[k] for k, coh in enumerate(cohorts)
                            if coh.segment_id == segment.segment_id and coh.channel == "third_party_listing"
                            and coh.start_day <= day < coh.asset_release_day_exclusive)
            if active_owned > usable:
                raise RuntimeError(f"owned capacity violation in {segment.segment_id} day {day}")
            if active_3p > segment.third_party_capacity_by_day[day - 1]:
                raise RuntimeError(f"third-party capacity violation in {segment.segment_id} day {day}")
            balances.append({
                "day": day,
                "segment_id": segment.segment_id,
                "owned_fleet_units": fleet,
                "maintenance_unavailable_units": maintenance,
                "usable_owned_capacity": usable,
                "active_owned_rentals": active_owned,
                "owned_idle_capacity": usable - active_owned,
                "third_party_capacity": segment.third_party_capacity_by_day[day - 1],
                "active_third_party_rentals": active_3p,
            })

    # Build an auditable event-based cash-flow ledger. Rental cash flows and
    # daily carrying costs occur at day-start; capex is at time zero; residual
    # value is realized at the end of the horizon.
    day_components = [
        {key: 0.0 for key in (
            "owned_rental_revenue_toman", "third_party_commission_revenue_toman",
            "third_party_rental_cash_collected_toman", "third_party_supplier_remittance_toman",
            "delivery_fee_cash_collected_toman", "logistics_cost_toman",
            "payment_processor_cost_toman", "owned_service_cost_toman",
            "third_party_service_cost_toman", "expected_risk_cost_toman",
        )} for _ in range(H + 1)
    ]
    for k, cohort in enumerate(cohorts):
        units = accepted[k]
        if units == 0:
            continue
        m = margins[k]
        day = cohort.start_day
        day_components[day]["owned_rental_revenue_toman"] += m["rental_revenue"] * units
        day_components[day]["third_party_commission_revenue_toman"] += m["commission_revenue"] * units
        day_components[day]["third_party_rental_cash_collected_toman"] += (
            cohort.rental_amount_per_unit_toman * units if cohort.channel == "third_party_listing" else 0.0
        )
        day_components[day]["third_party_supplier_remittance_toman"] += (
            m["supplier_remittance"] * units if cohort.channel == "third_party_listing" else 0.0
        )
        day_components[day]["delivery_fee_cash_collected_toman"] += m["delivery_fee"] * units
        day_components[day]["logistics_cost_toman"] += m["logistics_cost"] * units
        day_components[day]["payment_processor_cost_toman"] += m["payment_cost"] * units
        day_components[day]["owned_service_cost_toman"] += m["owned_service_cost"] * units
        day_components[day]["third_party_service_cost_toman"] += m["third_party_service_cost"] * units
        day_components[day]["expected_risk_cost_toman"] += m["risk_cost"] * units

    cashflow_events: list[dict[str, Any]] = []
    capex_event = {
        "event_id": "CAPEX_TIME_ZERO", "day_index": 0, "timing": "time_zero",
        "owned_rental_revenue_toman": 0.0, "third_party_commission_revenue_toman": 0.0,
        "third_party_rental_cash_collected_toman": 0.0, "third_party_supplier_remittance_toman": 0.0,
        "delivery_fee_cash_collected_toman": 0.0, "logistics_cost_toman": 0.0,
        "payment_processor_cost_toman": 0.0, "owned_service_cost_toman": 0.0,
        "third_party_service_cost_toman": 0.0, "expected_risk_cost_toman": 0.0,
        "existing_owned_fixed_cost_toman": 0.0, "new_owned_fixed_cost_toman": 0.0,
        "acquisition_capex_toman": capex, "terminal_residual_value_toman": 0.0,
        "net_cash_flow_toman": -capex, "discount_factor": 1.0,
        "discounted_net_cash_flow_toman": -capex,
    }
    cashflow_events.append(capex_event)
    for day in range(1, H + 1):
        existing_fixed = sum(seg.initial_owned_units * seg.fixed_owned_cost_per_unit_per_day_toman
                             for seg in segments)
        new_fixed = sum(
            buys[s] * seg.fixed_owned_cost_per_unit_per_day_toman
            for s, seg in enumerate(segments) if day > seg.purchase_lead_days
        )
        comp = day_components[day]
        net = (
            comp["owned_rental_revenue_toman"]
            + comp["third_party_rental_cash_collected_toman"]
            - comp["third_party_supplier_remittance_toman"]
            + comp["delivery_fee_cash_collected_toman"]
            - comp["logistics_cost_toman"]
            - comp["payment_processor_cost_toman"]
            - comp["owned_service_cost_toman"]
            - comp["third_party_service_cost_toman"]
            - comp["expected_risk_cost_toman"]
            - existing_fixed - new_fixed
        )
        df = _discount_factor(float(model.annual_discount_rate), day - 1)
        cashflow_events.append({
            "event_id": f"OPERATING_DAY_{day:04d}", "day_index": day, "timing": "day_start",
            **comp,
            "existing_owned_fixed_cost_toman": existing_fixed,
            "new_owned_fixed_cost_toman": new_fixed,
            "acquisition_capex_toman": 0.0, "terminal_residual_value_toman": 0.0,
            "net_cash_flow_toman": net, "discount_factor": df,
            "discounted_net_cash_flow_toman": net * df,
        })
    terminal_df = _discount_factor(float(model.annual_discount_rate), H)
    cashflow_events.append({
        "event_id": "TERMINAL_RESIDUAL_VALUE", "day_index": H, "timing": "horizon_end",
        "owned_rental_revenue_toman": 0.0, "third_party_commission_revenue_toman": 0.0,
        "third_party_rental_cash_collected_toman": 0.0, "third_party_supplier_remittance_toman": 0.0,
        "delivery_fee_cash_collected_toman": 0.0, "logistics_cost_toman": 0.0,
        "payment_processor_cost_toman": 0.0, "owned_service_cost_toman": 0.0,
        "third_party_service_cost_toman": 0.0, "expected_risk_cost_toman": 0.0,
        "existing_owned_fixed_cost_toman": 0.0, "new_owned_fixed_cost_toman": 0.0,
        "acquisition_capex_toman": 0.0, "terminal_residual_value_toman": terminal_residual,
        "net_cash_flow_toman": terminal_residual, "discount_factor": terminal_df,
        "discounted_net_cash_flow_toman": terminal_residual * terminal_df,
    })
    ledger_npv = sum(e["discounted_net_cash_flow_toman"] for e in cashflow_events)
    if abs(ledger_npv - npv) > max(1e-5, abs(npv) * 1e-9):
        raise RuntimeError(f"cash-flow ledger does not reconcile to NPV: ledger={ledger_npv}, model={npv}")

    # Accounting presentation is deliberately separated from management cash
    # economics. Principal/agent treatment never changes NPV cash flows.
    financial["optimized_npv_toman"] = float(npv)
    financial["baseline_npv_no_new_purchase_toman"] = None
    financial["incremental_npv_from_new_purchases_toman"] = None
    if model.delivery_fee_treatment == "gross_principal":
        financial["delivery_fee_reported_revenue_toman"] = financial["delivery_fee_cash_collected_toman"]
        financial["delivery_fee_net_pass_through_result_toman"] = 0.0
    else:
        financial["delivery_fee_reported_revenue_toman"] = 0.0
        financial["delivery_fee_net_pass_through_result_toman"] = (
            financial["delivery_fee_cash_collected_toman"] - financial["logistics_cost_toman"]
        )
    return {
        "status": status,
        "message": str(result.message),
        "npv": float(npv),
        "npv_by_segment": segment_npv_by_id,
        "accepted": accepted,
        "buys": buys,
        "balances": balances,
        "cashflow_events": cashflow_events,
        "segment_decisions": segment_decisions,
        "cohort_rows": cohort_rows,
        "financial": financial,
        "gap": getattr(result, "mip_gap", None),
    }


def solve_asset_portfolio(
    scenario: AssetPortfolioScenario | dict,
    *,
    time_limit_seconds: float = 30.0,
    mip_rel_gap: float = 0.0,
) -> AssetPortfolioPlan:
    """Maximize platform NPV by choosing new owned units and fulfilled demand.

    Third-party capacity and channel-level customer demand are exogenous inputs.
    The model does not choose a different listing for a customer, alter seller
    asking prices, or create third-party capacity.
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

    model = scenario if isinstance(scenario, AssetPortfolioScenario) else AssetPortfolioScenario.model_validate(scenario)
    optimized = _solve_model(model, force_no_purchase=False,
                             time_limit_seconds=time_limit, mip_rel_gap=gap_target)
    if optimized["npv"] is None:
        metadata = build_run_metadata(
            "deterministic_asset_portfolio_npv_optimization", "no_feasible_incumbent_no_optimality_claim",
            assumptions=["listing channel demand is fixed exogenous input", "third-party capacity is fixed exogenous input"],
            limitations=["model is deterministic and aggregate by segment", "no customer source substitution or supplier capacity response"],
            input_payload=model.model_dump(mode="json"), config_payload={"time_limit_seconds": time_limit, "mip_rel_gap": gap_target},
            solver_name="scipy.optimize.milp/HiGHS", solver_version=_highs_version(),
            termination_status=optimized["status"], solver_gap=optimized["gap"] if optimized["gap"] is not None else None,
            time_limit_seconds=time_limit, model_version=MODEL_VERSION, input_contract_version=MODEL_VERSION,
        )
        return AssetPortfolioPlan(
            status=optimized["status"], message=optimized["message"], objective_npv_toman=None,
            solver_gap=optimized["gap"], segment_decisions=[], cohort_allocations=[], day_balances=[],
            financial_summary=None, baseline_status=None, baseline_message=None,
            cashflow_events=[], data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
            run_metadata=metadata,
        )

    baseline = _solve_model(model, force_no_purchase=True,
                            time_limit_seconds=time_limit, mip_rel_gap=gap_target)
    financial = dict(optimized["financial"])
    baseline_npv = baseline["npv"]
    financial["baseline_npv_no_new_purchase_toman"] = baseline_npv
    financial["incremental_npv_from_new_purchases_toman"] = (
        float(optimized["npv"] - baseline_npv) if baseline_npv is not None else None
    )
    financial["delivery_fee_treatment"] = model.delivery_fee_treatment
    baseline_segment_npvs = baseline.get("npv_by_segment", {}) if baseline_npv is not None else {}
    for decision in optimized["segment_decisions"]:
        baseline_segment_npv = baseline_segment_npvs.get(decision["segment_id"])
        decision["baseline_segment_npv_no_purchase_toman"] = baseline_segment_npv
        decision["incremental_npv_due_to_purchase_toman"] = (
            decision["optimized_segment_npv_toman"] - baseline_segment_npv
            if baseline_segment_npv is not None else None
        )

    metadata = build_run_metadata(
        model_name="deterministic_multi_segment_asset_portfolio_npv_optimization",
        model_version=MODEL_VERSION,
        input_contract_version=MODEL_VERSION,
        optimality_scope=(
            "global_optimum_of_deterministic_integer_asset_portfolio_model_given_fixed_listing_channel_demand_"
            "fixed_third_party_capacity_fixed_prices_and_costs_single_time_zero_purchase_decision"
            if optimized["status"] == "optimal" else "no_global_optimality_claim"
        ),
        assumptions=[
            f"input data provenance is {model.data_provenance}: {model.data_provenance_note}",
            "customer rental interval is [start_day, return_day_exclusive); asset capacity is occupied until asset_release_day_exclusive",
            "customer demand is pre-segmented into owned-listing and third-party-listing channels",
            "the model does not substitute a different listing or choose the customer's asset",
            "third-party supplier asking prices and available capacities are fixed exogenous inputs",
            "third-party commission is a percentage of the posted equipment rental amount only",
            "owned assets are purchased once at time zero and arrive after the segment procurement lead time",
            "existing owned-asset acquisition cost is sunk and excluded; future carrying costs remain included",
            "capital cost is represented by annual discounting; no separate interest charge is double-counted",
            "terminal residual value applies only to newly purchased assets and is realized at the end of the horizon",
            "rental transaction cash contribution and all associated per-rental costs are timed at cohort start day",
            "the NPV is pre-tax and unlevered; working capital, debt financing, and tax cash flows are excluded",
            "all money inputs are constant nominal Toman over the horizon; no inflation or price/cost escalation is modelled",
            "purchase capex is paid at time zero even when procurement lead time delays asset availability",
            "daily fixed owned cost applies to all owned units from availability, rented or idle",
            "maintenance unavailable units are exogenous capacity blocks, not maintenance scheduling decisions",
            "payment processor fee is charged on rental amount plus customer delivery fee; deposits are excluded",
            "delivery fee treatment changes management reporting presentation, not cash NPV",
            "all financial outputs are management cash economics, not IFRS or GAAP revenue recognition",
        ],
        limitations=[
            "deterministic forecast; no uncertainty, scenario recourse, or risk-aversion term",
            "no demand substitution between owned and third-party listings; channel shares are fixed inputs",
            "third-party capacity is exogenous; no supplier onboarding, incentive, or participation decision",
            "single time-zero purchase decision per segment; no later replacement or purchase timing choice",
            "no cross-segment transfers or multi-location network design",
            "no routing decisions; logistics cost is an input per fulfilled rental and should be calibrated from routing analysis",
            "existing fleet acquisition cost and terminal resale value are excluded from incremental purchase decision",
            "no working capital, tax, debt-financing, inflation, or price/cost escalation model",
            "all transaction cash flows are simplified to cohort start day; intra-rental payment and cost timing is not modelled",
            "useful life must cover the modeled period after procurement; replacement within the horizon is not modeled",
            "the model cannot establish real profitability without calibrated demand, costs, prices, capacity and asset lifecycle data",
        ],
        input_payload=model.model_dump(mode="json"),
        config_payload={"time_limit_seconds": time_limit, "mip_rel_gap": gap_target},
        solver_name="scipy.optimize.milp/HiGHS", solver_version=_highs_version(),
        termination_status=optimized["status"], solver_gap=optimized["gap"] if optimized["gap"] is not None else None,
        time_limit_seconds=time_limit,
    )
    return AssetPortfolioPlan(
        status=optimized["status"], message=optimized["message"], objective_npv_toman=optimized["npv"],
        solver_gap=optimized["gap"],
        segment_decisions=optimized["segment_decisions"],
        cohort_allocations=optimized["cohort_rows"],
        day_balances=optimized["balances"],
        cashflow_events=optimized["cashflow_events"],
        financial_summary=financial,
        baseline_status=baseline["status"], baseline_message=baseline["message"],
        data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
        run_metadata=metadata,
    )


def build_asset_portfolio_sensitivity(
    scenario: AssetPortfolioScenario | dict,
    *,
    demand_multipliers: list[float] | None = None,
    acquisition_cost_multipliers: list[float] | None = None,
    third_party_price_multipliers: list[float] | None = None,
    logistics_cost_multipliers: list[float] | None = None,
    commission_rate_values: list[float] | None = None,
    annual_discount_rate_values: list[float] | None = None,
    time_limit_seconds: float = 30.0,
) -> list[dict[str, Any]]:
    """Run transparent one-factor synthetic/assumption sensitivity scenarios.

    Multipliers change assumed inputs for analysis only. In particular,
    third-party price multipliers are scenario shocks to observed owner asking
    prices; the platform does not set or alter those prices.
    """
    base = scenario if isinstance(scenario, AssetPortfolioScenario) else AssetPortfolioScenario.model_validate(scenario)
    # A default commission sensitivity row must preserve the scenario's
    # potentially different segment-level commission rates. Only an explicit
    # `commission_rate_values` list represents a global uniform-rate shock.
    groups: list[tuple[str, list[float | None]]] = [
        ("demand", demand_multipliers or [1.0]),
        ("acquisition_cost", acquisition_cost_multipliers or [1.0]),
        ("third_party_posted_price", third_party_price_multipliers or [1.0]),
        ("logistics_cost", logistics_cost_multipliers or [1.0]),
        ("commission_rate", commission_rate_values if commission_rate_values is not None else [None]),
        ("annual_discount_rate", annual_discount_rate_values or [float(base.annual_discount_rate)]),
    ]
    results: list[dict[str, Any]] = []
    base_payload = base.model_dump(mode="json")
    for dimension, multipliers in groups:
        for multiplier in multipliers:
            is_segment_specific_commission_base = dimension == "commission_rate" and multiplier is None
            if not is_segment_specific_commission_base:
                if isinstance(multiplier, bool) or not isfinite(float(multiplier)) or float(multiplier) < 0:
                    raise ValueError("sensitivity inputs must be finite and non-negative")
            if dimension == "demand" and float(multiplier) <= 0:
                raise ValueError("demand multiplier must be strictly positive")
            payload = deepcopy(base_payload)
            scenario_suffix = (
                "segment_specific_base" if is_segment_specific_commission_base else f"{dimension}_{float(multiplier):g}"
            )
            payload["scenario_id"] = f"{base.scenario_id}__{scenario_suffix}"
            if dimension == "demand":
                kept = []
                for cohort in payload["demand_cohorts"]:
                    cohort["demand_units"] = int(floor(cohort["demand_units"] * multiplier + 0.5))
                    if cohort["demand_units"] > 0:
                        kept.append(cohort)
                payload["demand_cohorts"] = kept
            elif dimension == "acquisition_cost":
                for segment in payload["segments"]:
                    segment["acquisition_cost_per_unit_toman"] *= multiplier
            elif dimension == "third_party_posted_price":
                for cohort in payload["demand_cohorts"]:
                    if cohort["channel"] == "third_party_listing":
                        cohort["rental_amount_per_unit_toman"] *= multiplier
            elif dimension == "logistics_cost":
                for cohort in payload["demand_cohorts"]:
                    cohort["logistics_cost_per_unit_toman"] *= multiplier
            elif dimension == "commission_rate":
                if multiplier is not None:
                    if not 0 <= float(multiplier) <= 1:
                        raise ValueError("commission_rate_values must be in [0, 1]")
                    # Explicit values are global policy shocks applied uniformly
                    # to all segments. The default None row leaves each segment
                    # at its independently configured base rate.
                    for segment in payload["segments"]:
                        segment["commission_rate"] = float(multiplier)
            elif dimension == "annual_discount_rate":
                if not 0 <= multiplier <= 1:
                    raise ValueError("annual_discount_rate_values must be in [0, 1]")
                payload["annual_discount_rate"] = multiplier
            altered = AssetPortfolioScenario.model_validate(payload)
            plan = solve_asset_portfolio(altered, time_limit_seconds=time_limit_seconds)
            results.append({
                "dimension": dimension,
                "input_value": None if multiplier is None else float(multiplier),
                "input_value_type": (
                    "segment_specific_base_rates" if is_segment_specific_commission_base
                    else ("absolute_rate" if dimension in {"commission_rate", "annual_discount_rate"} else "multiplier")
                ),
                "commission_rates_by_segment": {
                    segment.segment_id: float(segment.commission_rate) for segment in altered.segments
                },
                "scenario_id": altered.scenario_id,
                "status": plan.status,
                "objective_npv_toman": plan.objective_npv_toman,
                "baseline_npv_no_new_purchase_toman": (
                    plan.financial_summary.baseline_npv_no_new_purchase_toman if plan.financial_summary else None
                ),
                "incremental_npv_from_new_purchases_toman": (
                    plan.financial_summary.incremental_npv_from_new_purchases_toman if plan.financial_summary else None
                ),
                "new_purchase_units": sum(d.recommended_new_purchase_units for d in plan.segment_decisions),
                "total_demand_units": sum(c.demand_units for c in altered.demand_cohorts),
                "input_hash": plan.run_metadata.input_hash,
                "assumption_notice": "one-factor scenario shock; not a forecast or platform-controlled supplier price",
            })
    return results
