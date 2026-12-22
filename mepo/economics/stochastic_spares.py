"""Two-stage stochastic spare-parts planning with scenario recourse.

Regular orders are first-stage decisions shared by every uncertainty scenario.
After a scenario is revealed, the model may place emergency orders, carry
inventory, record planned/corrective shortages and incur safety-stock deficits.
The model is a two-stage approximation: the full scenario is revealed before
recourse, so it does not enforce day-by-day non-anticipativity within a scenario.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from mepo.economics.preventive import PreventiveMaintenancePlan
from mepo.economics.spares import (
    MaintenancePartRequirement,
    SparePartInventory,
    SparePartSupplierOption,
)
from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata, stable_payload_hash


class CorrectiveSpareDemand(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    demand_id: str = Field(min_length=1)
    part_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    day_index: StrictInt = Field(ge=0)
    quantity_units: StrictInt = Field(gt=0)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_nonblank(self):
        if not all(x.strip() for x in (self.demand_id, self.part_id, self.location_id, self.source_note)):
            raise ValueError("demand, part, location and source_note must be non-blank")
        return self


class SupplierDeliveryShock(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    supplier_id: str = Field(min_length=1)
    order_day_index: StrictInt = Field(ge=0)
    outcome: Literal["on_time", "delayed", "failed"] = "on_time"
    delay_days: StrictInt = Field(default=0, ge=0, le=3650)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_shock(self):
        if not self.supplier_id.strip() or not self.source_note.strip():
            raise ValueError("supplier_id and source_note must be non-blank")
        if self.outcome == "delayed" and self.delay_days < 1:
            raise ValueError("delayed delivery requires delay_days >= 1")
        if self.outcome != "delayed" and self.delay_days != 0:
            raise ValueError("delay_days must be zero unless outcome is delayed")
        return self


class SpareUncertaintyScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    scenario_id: str = Field(min_length=1)
    probability: PositiveFinite
    corrective_demands: list[CorrectiveSpareDemand] = Field(default_factory=list)
    supplier_delivery_shocks: list[SupplierDeliveryShock] = Field(default_factory=list)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_scenario(self):
        if not self.scenario_id.strip() or not self.source_note.strip():
            raise ValueError("scenario_id and source_note must be non-blank")
        demand_ids = [x.demand_id for x in self.corrective_demands]
        if len(demand_ids) != len(set(demand_ids)):
            raise ValueError("corrective demand IDs must be unique within a scenario")
        shock_keys = [(x.supplier_id, x.order_day_index) for x in self.supplier_delivery_shocks]
        if len(shock_keys) != len(set(shock_keys)):
            raise ValueError("a supplier/order-day delivery shock may appear only once per scenario")
        return self


class EmergencySpareSupplierOption(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    supplier_id: str = Field(min_length=1)
    part_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    lead_time_days: StrictInt = Field(ge=0, le=3650)
    unit_cost_toman: NonNegativeFinite
    fixed_order_cost_toman: NonNegativeFinite = 0.0
    minimum_order_quantity: StrictInt = Field(default=1, ge=1)
    maximum_order_quantity: StrictInt = Field(gt=0)
    supplier_daily_capacity_units: StrictInt = Field(gt=0)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_supplier(self):
        if not all(x.strip() for x in (self.supplier_id, self.part_id, self.location_id, self.source_note)):
            raise ValueError("supplier, part, location and source_note must be non-blank")
        if self.minimum_order_quantity > self.maximum_order_quantity:
            raise ValueError("minimum_order_quantity cannot exceed maximum_order_quantity")
        return self


class StochasticSparePlanningScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    scenario_id: str = Field(min_length=1)
    horizon_days: StrictInt = Field(gt=0, le=3650)
    annual_discount_rate: UnitInterval = 0.0
    maintenance_plan: PreventiveMaintenancePlan | None = None
    planned_part_requirements: list[MaintenancePartRequirement] = Field(default_factory=list)
    inventories: list[SparePartInventory] = Field(min_length=1)
    regular_supplier_options: list[SparePartSupplierOption] = Field(default_factory=list)
    emergency_supplier_options: list[EmergencySpareSupplierOption] = Field(default_factory=list)
    uncertainty_scenarios: list[SpareUncertaintyScenario] = Field(min_length=1)
    planned_part_shortage_penalty_per_unit_toman: NonNegativeFinite = 250_000.0
    corrective_part_shortage_penalty_per_unit_toman: NonNegativeFinite = 500_000.0
    safety_stock_shortfall_penalty_per_unit_toman: NonNegativeFinite = 25_000.0
    risk_aversion_lambda: NonNegativeFinite = 0.0
    cvar_confidence_level: float = Field(default=0.90, gt=0.0, lt=1.0)
    time_limit_seconds: PositiveFinite = 30.0
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_relations(self):
        if not self.scenario_id.strip() or not self.data_provenance_note.strip():
            raise ValueError("scenario_id and provenance note must be non-blank")
        probs = [float(s.probability) for s in self.uncertainty_scenarios]
        if abs(sum(probs) - 1.0) > 1e-8:
            raise ValueError("uncertainty scenario probabilities must sum to 1")
        scen_ids = [s.scenario_id for s in self.uncertainty_scenarios]
        if len(scen_ids) != len(set(scen_ids)):
            raise ValueError("uncertainty scenario IDs must be unique")
        inventory_keys = [(x.part_id, x.location_id) for x in self.inventories]
        if len(inventory_keys) != len(set(inventory_keys)):
            raise ValueError("inventory must contain one row per part/location")
        inventory_set = set(inventory_keys)
        if self.planned_part_requirements and self.maintenance_plan is None:
            raise ValueError("planned part requirements require a fixed preventive maintenance plan")
        if self.maintenance_plan is not None and self.maintenance_plan.horizon_days != self.horizon_days:
            raise ValueError("maintenance plan horizon must match stochastic spare horizon")
        requirement_keys = [(x.task_id, x.part_id, x.location_id) for x in self.planned_part_requirements]
        if len(requirement_keys) != len(set(requirement_keys)):
            raise ValueError("duplicate planned task/part/location requirements are not allowed; aggregate quantities first")
        if self.maintenance_plan is not None:
            decisions = {x.task_id: x for x in self.maintenance_plan.decisions}
            for req in self.planned_part_requirements:
                decision = decisions.get(req.task_id)
                if decision is None:
                    raise ValueError(f"planned part requirement references unknown maintenance task {req.task_id!r}")
                if decision.status != "scheduled" or decision.selected_day_index is None:
                    raise ValueError(f"planned part requirement task {req.task_id!r} is not scheduled")
                if not 0 <= decision.selected_day_index < self.horizon_days:
                    raise ValueError("scheduled maintenance day is outside stochastic spare horizon")
        demand_keys = set()
        for scen in self.uncertainty_scenarios:
            for dem in scen.corrective_demands:
                if dem.day_index >= self.horizon_days:
                    raise ValueError(f"corrective demand {dem.demand_id!r} falls outside horizon")
                demand_keys.add((dem.part_id, dem.location_id))
        planned_keys = {(x.part_id, x.location_id) for x in self.planned_part_requirements}
        regular_keys = {(x.part_id, x.location_id) for x in self.regular_supplier_options}
        emergency_keys = {(x.part_id, x.location_id) for x in self.emergency_supplier_options}
        missing = (demand_keys | planned_keys | regular_keys | emergency_keys) - inventory_set
        if missing:
            raise ValueError(f"spare demand/supplier options lack inventory rows: {sorted(missing)[:8]}")
        regular_ids = {x.supplier_id for x in self.regular_supplier_options}
        emergency_ids = {x.supplier_id for x in self.emergency_supplier_options}
        if regular_ids & emergency_ids:
            raise ValueError("regular and emergency supplier IDs must be disjoint")
        self._validate_supplier_options(self.regular_supplier_options, "regular")
        self._validate_supplier_options(self.emergency_supplier_options, "emergency")
        for scen in self.uncertainty_scenarios:
            for shock in scen.supplier_delivery_shocks:
                if shock.supplier_id not in regular_ids:
                    raise ValueError(f"delivery shock references unknown regular supplier {shock.supplier_id!r}")
                if shock.order_day_index >= self.horizon_days:
                    raise ValueError("supplier shock order day falls outside horizon")
        return self

    @staticmethod
    def _validate_supplier_options(options, label):
        keys = [(x.supplier_id, x.part_id, x.location_id) for x in options]
        if len(keys) != len(set(keys)):
            raise ValueError(f"duplicate {label} supplier/part/location options are not allowed")
        capacities: dict[str, set[int]] = defaultdict(set)
        for row in options:
            capacities[row.supplier_id].add(int(row.supplier_daily_capacity_units))
        inconsistent = [sid for sid, values in capacities.items() if len(values) > 1]
        if inconsistent:
            raise ValueError(f"{label} supplier capacity must be consistent across options: {inconsistent}")


class StochasticFirstStageOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supplier_id: str
    part_id: str
    location_id: str
    order_day_index: StrictInt = Field(ge=0)
    nominal_arrival_day_index: StrictInt = Field(ge=0)
    quantity_units: StrictInt = Field(gt=0)
    unit_cost_toman: NonNegativeFinite
    fixed_order_cost_toman: NonNegativeFinite
    total_cost_npv_toman: NonNegativeFinite
    source_note: str


class StochasticEmergencyOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str
    supplier_id: str
    part_id: str
    location_id: str
    order_day_index: StrictInt = Field(ge=0)
    arrival_day_index: StrictInt = Field(ge=0)
    quantity_units: StrictInt = Field(gt=0)
    unit_cost_toman: NonNegativeFinite
    fixed_order_cost_toman: NonNegativeFinite
    total_cost_npv_toman: NonNegativeFinite
    source_note: str


class StochasticInventoryDay(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str
    part_id: str
    location_id: str
    day_index: StrictInt = Field(ge=0)
    opening_units: StrictInt = Field(ge=0)
    regular_receipts_units: StrictInt = Field(ge=0)
    emergency_receipts_units: StrictInt = Field(ge=0)
    planned_demand_units: StrictInt = Field(ge=0)
    planned_unmet_units: StrictInt = Field(ge=0)
    corrective_demand_units: StrictInt = Field(ge=0)
    corrective_unmet_units: StrictInt = Field(ge=0)
    closing_units: StrictInt = Field(ge=0)
    safety_stock_units: StrictInt = Field(ge=0)
    safety_stock_shortfall_units: StrictInt = Field(ge=0)


class StochasticUnmetSpareDemand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str
    part_id: str
    location_id: str
    day_index: StrictInt = Field(ge=0)
    demand_type: Literal["planned_maintenance", "corrective"]
    demand_units: StrictInt = Field(gt=0)
    unmet_units: StrictInt = Field(ge=0)
    shortage_cost_npv_toman: NonNegativeFinite


class StochasticSpareScenarioResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str
    probability: UnitInterval
    recourse_cost_npv_toman: NonNegativeFinite
    emergency_procurement_cost_npv_toman: NonNegativeFinite
    inventory_holding_cost_npv_toman: NonNegativeFinite
    planned_shortage_cost_npv_toman: NonNegativeFinite
    corrective_shortage_cost_npv_toman: NonNegativeFinite
    safety_stock_shortfall_cost_npv_toman: NonNegativeFinite
    emergency_orders: list[StochasticEmergencyOrder]
    inventory_projection: list[StochasticInventoryDay]
    unmet_spare_demands: list[StochasticUnmetSpareDemand]


class StochasticSparePlanningResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_name: str = "two_stage_stochastic_spare_parts_planning_milp"
    model_version: str = "0.23.0"
    scenario_id: str
    horizon_days: StrictInt
    termination_status: Literal["optimal", "time_limit", "infeasible", "solver_error"]
    objective_total_system_cost_npv_toman: NonNegativeFinite | None
    fixed_preventive_plan_cost_npv_toman: NonNegativeFinite
    first_stage_regular_procurement_cost_npv_toman: NonNegativeFinite
    expected_recourse_cost_npv_toman: NonNegativeFinite | None
    cvar_recourse_cost_npv_toman: NonNegativeFinite | None
    risk_aversion_lambda: NonNegativeFinite
    cvar_confidence_level: float
    first_stage_regular_orders: list[StochasticFirstStageOrder]
    scenario_results: list[StochasticSpareScenarioResult]
    mip_gap: float | None
    solver_message: str
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str
    input_hash: str
    limitations: list[str]
    run_metadata: dict


class _Vars:
    def __init__(self):
        self.lb: list[float] = []
        self.ub: list[float] = []
        self.integrality: list[int] = []
        self.cost: list[float] = []

    def add(self, lb=0.0, ub=np.inf, integer=True, cost=0.0):
        idx = len(self.lb)
        self.lb.append(float(lb)); self.ub.append(float(ub))
        self.integrality.append(1 if integer else 0); self.cost.append(float(cost))
        return idx


def _discount(rate: float, day: int) -> float:
    return (1.0 + rate) ** (-(day / 365.0))


def _weighted_cvar(weighted_losses: list[tuple[float, float]], confidence: float) -> float:
    """Exact upper-tail CVaR for a finite discrete distribution."""
    candidates = sorted({0.0, *(float(loss) for _, loss in weighted_losses)})
    tail_mass = 1.0 - float(confidence)
    return min(
        eta + sum(float(prob) * max(0.0, float(loss) - eta) for prob, loss in weighted_losses) / tail_mass
        for eta in candidates
    )


def solve_stochastic_spare_planning(scenario: StochasticSparePlanningScenario | dict) -> StochasticSparePlanningResult:
    """Solve first-stage regular ordering plus scenario-specific emergency recourse."""
    model = scenario if isinstance(scenario, StochasticSparePlanningScenario) else StochasticSparePlanningScenario.model_validate(scenario)
    horizon = int(model.horizon_days)
    rate = float(model.annual_discount_rate)
    scenarios = model.uncertainty_scenarios
    inventory_by_key = {(x.part_id, x.location_id): x for x in model.inventories}

    planned_by_key_day: dict[tuple[str, str, int], int] = defaultdict(int)
    if model.maintenance_plan is not None:
        decisions = {x.task_id: x for x in model.maintenance_plan.decisions}
        for req in model.planned_part_requirements:
            day = decisions[req.task_id].selected_day_index
            if day is not None:
                planned_by_key_day[(req.part_id, req.location_id, int(day))] += int(req.quantity_units)

    corrective_by_scenario_key_day: dict[tuple[str, str, str, int], int] = defaultdict(int)
    for scen in scenarios:
        for demand in scen.corrective_demands:
            corrective_by_scenario_key_day[(scen.scenario_id, demand.part_id, demand.location_id, int(demand.day_index))] += int(demand.quantity_units)

    vars_ = _Vars()
    regular_q: dict[tuple[int, int], int] = {}
    regular_y: dict[tuple[int, int], int] = {}
    for oi, option in enumerate(model.regular_supplier_options):
        for day in range(max(0, horizon - int(option.lead_time_days))):
            q = vars_.add(ub=int(option.maximum_order_quantity), integer=True,
                          cost=float(option.unit_cost_toman) * _discount(rate, day))
            y = vars_.add(ub=1, integer=True,
                          cost=float(option.fixed_order_cost_toman) * _discount(rate, day))
            regular_q[(oi, day)] = q; regular_y[(oi, day)] = y

    emergency_q: dict[tuple[int, str, int], int] = {}
    emergency_y: dict[tuple[int, str, int], int] = {}
    for si, scen in enumerate(scenarios):
        for oi, option in enumerate(model.emergency_supplier_options):
            for day in range(horizon):
                if day + int(option.lead_time_days) >= horizon:
                    continue
                q = vars_.add(ub=int(option.maximum_order_quantity), integer=True,
                              cost=float(scen.probability) * float(option.unit_cost_toman) * _discount(rate, day))
                y = vars_.add(ub=1, integer=True,
                              cost=float(scen.probability) * float(option.fixed_order_cost_toman) * _discount(rate, day))
                emergency_q[(oi, scen.scenario_id, day)] = q
                emergency_y[(oi, scen.scenario_id, day)] = y

    closing_idx: dict[tuple[str, str, str, int], int] = {}
    safety_short_idx: dict[tuple[str, str, str, int], int] = {}
    unmet_planned_idx: dict[tuple[str, str, str, int], int] = {}
    unmet_corrective_idx: dict[tuple[str, str, str, int], int] = {}
    for scen in scenarios:
        sid = scen.scenario_id
        for (part, loc), inv in inventory_by_key.items():
            for day in range(horizon):
                factor = float(scen.probability) * _discount(rate, day + 1)
                closing_idx[(sid, part, loc, day)] = vars_.add(
                    ub=np.inf, integer=True,
                    cost=factor * float(inv.holding_cost_per_unit_day_toman),
                )
                safety_short_idx[(sid, part, loc, day)] = vars_.add(
                    ub=int(inv.safety_stock_units), integer=True,
                    cost=float(scen.probability) * _discount(rate, day + 1) * float(model.safety_stock_shortfall_penalty_per_unit_toman),
                )
                planned_d = planned_by_key_day.get((part, loc, day), 0)
                corrective_d = corrective_by_scenario_key_day.get((sid, part, loc, day), 0)
                if planned_d:
                    unmet_planned_idx[(sid, part, loc, day)] = vars_.add(
                        ub=planned_d, integer=True,
                        cost=float(scen.probability) * _discount(rate, day) * float(model.planned_part_shortage_penalty_per_unit_toman),
                    )
                if corrective_d:
                    unmet_corrective_idx[(sid, part, loc, day)] = vars_.add(
                        ub=corrective_d, integer=True,
                        cost=float(scen.probability) * _discount(rate, day) * float(model.corrective_part_shortage_penalty_per_unit_toman),
                    )

    # Scenario recourse loss expressions are retained for CVaR linearization.
    recourse_expr: dict[str, dict[int, float]] = {s.scenario_id: defaultdict(float) for s in scenarios}
    emergency_cost_expr: dict[str, dict[int, float]] = {s.scenario_id: defaultdict(float) for s in scenarios}
    holding_cost_expr: dict[str, dict[int, float]] = {s.scenario_id: defaultdict(float) for s in scenarios}
    planned_short_expr: dict[str, dict[int, float]] = {s.scenario_id: defaultdict(float) for s in scenarios}
    corrective_short_expr: dict[str, dict[int, float]] = {s.scenario_id: defaultdict(float) for s in scenarios}
    safety_short_expr: dict[str, dict[int, float]] = {s.scenario_id: defaultdict(float) for s in scenarios}
    for (oi, sid, day), q in emergency_q.items():
        opt = model.emergency_supplier_options[oi]
        coeff = float(opt.unit_cost_toman) * _discount(rate, day)
        recourse_expr[sid][q] += coeff; emergency_cost_expr[sid][q] += coeff
        y = emergency_y[(oi, sid, day)]
        fcoeff = float(opt.fixed_order_cost_toman) * _discount(rate, day)
        recourse_expr[sid][y] += fcoeff; emergency_cost_expr[sid][y] += fcoeff
    for (sid, part, loc, day), idx in closing_idx.items():
        coeff = float(inventory_by_key[(part, loc)].holding_cost_per_unit_day_toman) * _discount(rate, day + 1)
        recourse_expr[sid][idx] += coeff; holding_cost_expr[sid][idx] += coeff
    for (sid, part, loc, day), idx in unmet_planned_idx.items():
        coeff = float(model.planned_part_shortage_penalty_per_unit_toman) * _discount(rate, day)
        recourse_expr[sid][idx] += coeff; planned_short_expr[sid][idx] += coeff
    for (sid, part, loc, day), idx in unmet_corrective_idx.items():
        coeff = float(model.corrective_part_shortage_penalty_per_unit_toman) * _discount(rate, day)
        recourse_expr[sid][idx] += coeff; corrective_short_expr[sid][idx] += coeff
    for (sid, part, loc, day), idx in safety_short_idx.items():
        coeff = float(model.safety_stock_shortfall_penalty_per_unit_toman) * _discount(rate, day + 1)
        recourse_expr[sid][idx] += coeff; safety_short_expr[sid][idx] += coeff

    eta_idx = None
    xi_idx: dict[str, int] = {}
    lam = float(model.risk_aversion_lambda)
    alpha = float(model.cvar_confidence_level)
    if lam > 0:
        eta_idx = vars_.add(lb=0.0, ub=np.inf, integer=False, cost=lam)
        for scen in scenarios:
            xi_idx[scen.scenario_id] = vars_.add(
                lb=0.0, ub=np.inf, integer=False,
                cost=lam * float(scen.probability) / (1.0 - alpha),
            )

    row_terms: list[dict[int, float]] = []
    row_lbs: list[float] = []
    row_ubs: list[float] = []

    def add_row(terms: dict[int, float], lb=-np.inf, ub=np.inf):
        row_terms.append({k: v for k, v in terms.items() if abs(v) > 1e-12})
        row_lbs.append(float(lb)); row_ubs.append(float(ub))

    # Regular supplier order activation and shared per-supplier/day capacity.
    for (oi, day), q in regular_q.items():
        opt = model.regular_supplier_options[oi]
        y = regular_y[(oi, day)]
        add_row({q: 1.0, y: -float(opt.maximum_order_quantity)}, ub=0.0)
        add_row({q: 1.0, y: -float(opt.minimum_order_quantity)}, lb=0.0)
    for supplier_id in sorted({x.supplier_id for x in model.regular_supplier_options}):
        cap = next(x.supplier_daily_capacity_units for x in model.regular_supplier_options if x.supplier_id == supplier_id)
        for day in range(horizon):
            terms = {q: 1.0 for (oi, d), q in regular_q.items()
                     if d == day and model.regular_supplier_options[oi].supplier_id == supplier_id}
            if terms:
                add_row(terms, ub=float(cap))

    # Emergency order activation and shared supplier/day capacity within each scenario.
    for (oi, sid, day), q in emergency_q.items():
        opt = model.emergency_supplier_options[oi]
        y = emergency_y[(oi, sid, day)]
        add_row({q: 1.0, y: -float(opt.maximum_order_quantity)}, ub=0.0)
        add_row({q: 1.0, y: -float(opt.minimum_order_quantity)}, lb=0.0)
    for scen in scenarios:
        sid = scen.scenario_id
        for supplier_id in sorted({x.supplier_id for x in model.emergency_supplier_options}):
            cap = next(x.supplier_daily_capacity_units for x in model.emergency_supplier_options if x.supplier_id == supplier_id)
            for day in range(horizon):
                terms = {q: 1.0 for (oi, ssid, d), q in emergency_q.items()
                         if ssid == sid and d == day and model.emergency_supplier_options[oi].supplier_id == supplier_id}
                if terms:
                    add_row(terms, ub=float(cap))

    # Scenario-specific inventory conservation and safety stock.
    shock_by_scenario = {}
    for scen in scenarios:
        shock_by_scenario[scen.scenario_id] = {
            (x.supplier_id, int(x.order_day_index)): x for x in scen.supplier_delivery_shocks
        }
    regular_by_key: dict[tuple[str, str], list[int]] = defaultdict(list)
    for oi, opt in enumerate(model.regular_supplier_options):
        regular_by_key[(opt.part_id, opt.location_id)].append(oi)
    emergency_by_key: dict[tuple[str, str], list[int]] = defaultdict(list)
    for oi, opt in enumerate(model.emergency_supplier_options):
        emergency_by_key[(opt.part_id, opt.location_id)].append(oi)

    for scen in scenarios:
        sid = scen.scenario_id
        for (part, loc), inv in inventory_by_key.items():
            for day in range(horizon):
                terms: dict[int, float] = {closing_idx[(sid, part, loc, day)]: 1.0}
                if day > 0:
                    terms[closing_idx[(sid, part, loc, day - 1)]] = -1.0
                # Regular orders are common first-stage variables, but receipt timing differs by scenario.
                for oi in regular_by_key.get((part, loc), []):
                    opt = model.regular_supplier_options[oi]
                    for order_day in range(horizon):
                        shock = shock_by_scenario[sid].get((opt.supplier_id, order_day))
                        outcome = "on_time" if shock is None else shock.outcome
                        if outcome == "failed":
                            continue
                        delay = 0 if shock is None or outcome == "on_time" else int(shock.delay_days)
                        arrival = order_day + int(opt.lead_time_days) + delay
                        if arrival == day:
                            terms[regular_q[(oi, order_day)]] = terms.get(regular_q[(oi, order_day)], 0.0) - 1.0
                # Emergency recourse orders arrive on declared lead-time day.
                for oi in emergency_by_key.get((part, loc), []):
                    opt = model.emergency_supplier_options[oi]
                    order_day = day - int(opt.lead_time_days)
                    q = emergency_q.get((oi, sid, order_day))
                    if q is not None:
                        terms[q] = terms.get(q, 0.0) - 1.0
                planned_d = planned_by_key_day.get((part, loc, day), 0)
                corrective_d = corrective_by_scenario_key_day.get((sid, part, loc, day), 0)
                if planned_d:
                    u = unmet_planned_idx[(sid, part, loc, day)]
                    terms[u] = terms.get(u, 0.0) - 1.0
                if corrective_d:
                    u = unmet_corrective_idx[(sid, part, loc, day)]
                    terms[u] = terms.get(u, 0.0) - 1.0
                rhs = -(planned_d + corrective_d)
                add_row(terms, lb=rhs, ub=rhs)
                # Closing stock + slack >= safety stock.
                add_row({closing_idx[(sid, part, loc, day)]: 1.0,
                         safety_short_idx[(sid, part, loc, day)]: 1.0},
                        lb=float(inv.safety_stock_units))

    # CVaR(recourse cost) <= eta + E[xi]/(1-alpha); L_s - eta - xi <= 0.
    if lam > 0 and eta_idx is not None:
        for scen in scenarios:
            terms = dict(recourse_expr[scen.scenario_id])
            terms[eta_idx] = terms.get(eta_idx, 0.0) - 1.0
            terms[xi_idx[scen.scenario_id]] = -1.0
            add_row(terms, ub=0.0)

    rr: list[int] = []; cc: list[int] = []; vv: list[float] = []
    for ri, terms in enumerate(row_terms):
        for col, value in terms.items():
            rr.append(ri); cc.append(col); vv.append(value)
    matrix = coo_matrix((vv, (rr, cc)), shape=(len(row_terms), len(vars_.lb))).tocsc()
    result = milp(
        c=np.asarray(vars_.cost, dtype=float),
        integrality=np.asarray(vars_.integrality, dtype=int),
        bounds=Bounds(np.asarray(vars_.lb, dtype=float), np.asarray(vars_.ub, dtype=float)),
        constraints=LinearConstraint(matrix, np.asarray(row_lbs, dtype=float), np.asarray(row_ubs, dtype=float)),
        options={"time_limit": float(model.time_limit_seconds), "mip_rel_gap": 0.0},
    )

    status: Literal["optimal", "time_limit", "infeasible", "solver_error"] = (
        "optimal" if result.status == 0 else ("time_limit" if result.status == 1 else ("infeasible" if result.status == 2 else "solver_error"))
    )
    fixed_maintenance_cost = 0.0
    if model.maintenance_plan is not None and model.maintenance_plan.objective_total_expected_cost_npv_toman is not None:
        fixed_maintenance_cost = float(model.maintenance_plan.objective_total_expected_cost_npv_toman)
    if result.x is None:
        return StochasticSparePlanningResult(
            scenario_id=model.scenario_id, horizon_days=horizon, termination_status=status,
            objective_total_system_cost_npv_toman=None,
            fixed_preventive_plan_cost_npv_toman=fixed_maintenance_cost,
            first_stage_regular_procurement_cost_npv_toman=0.0,
            expected_recourse_cost_npv_toman=None, cvar_recourse_cost_npv_toman=None,
            risk_aversion_lambda=lam, cvar_confidence_level=alpha,
            first_stage_regular_orders=[], scenario_results=[], mip_gap=None,
            solver_message=str(result.message), data_provenance=model.data_provenance,
            data_provenance_note=model.data_provenance_note,
            input_hash=stable_payload_hash(model.model_dump(mode="json")),
            limitations=_LIMITATIONS, run_metadata=build_run_metadata(
                "two_stage_stochastic_spare_parts_planning_milp", "no feasible incumbent returned",
                assumptions=_ASSUMPTIONS, limitations=_LIMITATIONS,
                input_payload=model.model_dump(mode="json"), config_payload={"solver": "scipy.optimize.milp"},
                solver_name="scipy.optimize.milp", termination_status=status,
                time_limit_seconds=float(model.time_limit_seconds), model_version="0.23.0", input_contract_version="0.23.0",
            ),
        )

    x = np.asarray(result.x, dtype=float)
    first_orders: list[StochasticFirstStageOrder] = []
    first_stage_cost = 0.0
    for (oi, day), qidx in sorted(regular_q.items()):
        qty = int(round(x[qidx]))
        if qty <= 0:
            continue
        opt = model.regular_supplier_options[oi]
        yval = x[regular_y[(oi, day)]] > 0.5
        fixed = float(opt.fixed_order_cost_toman) if yval else 0.0
        total = qty * float(opt.unit_cost_toman) + fixed
        pv = total * _discount(rate, day)
        first_stage_cost += pv
        first_orders.append(StochasticFirstStageOrder(
            supplier_id=opt.supplier_id, part_id=opt.part_id, location_id=opt.location_id,
            order_day_index=day, nominal_arrival_day_index=day + int(opt.lead_time_days),
            quantity_units=qty, unit_cost_toman=opt.unit_cost_toman,
            fixed_order_cost_toman=fixed, total_cost_npv_toman=pv, source_note=opt.source_note,
        ))

    scenario_results: list[StochasticSpareScenarioResult] = []
    expected_recourse = 0.0
    cvar_value = 0.0
    scenario_costs: dict[str, float] = {}
    for scen in scenarios:
        sid = scen.scenario_id
        emergency_orders: list[StochasticEmergencyOrder] = []
        emergency_cost = 0.0
        for (oi, ssid, day), qidx in sorted(emergency_q.items()):
            if ssid != sid:
                continue
            qty = int(round(x[qidx]))
            if qty <= 0:
                continue
            opt = model.emergency_supplier_options[oi]
            fixed = float(opt.fixed_order_cost_toman) if x[emergency_y[(oi, sid, day)]] > 0.5 else 0.0
            total = qty * float(opt.unit_cost_toman) + fixed
            pv = total * _discount(rate, day)
            emergency_cost += pv
            emergency_orders.append(StochasticEmergencyOrder(
                scenario_id=sid, supplier_id=opt.supplier_id, part_id=opt.part_id, location_id=opt.location_id,
                order_day_index=day, arrival_day_index=day + int(opt.lead_time_days),
                quantity_units=qty, unit_cost_toman=opt.unit_cost_toman,
                fixed_order_cost_toman=fixed, total_cost_npv_toman=pv, source_note=opt.source_note,
            ))
        inventory_projection: list[StochasticInventoryDay] = []
        unmet_rows: list[StochasticUnmetSpareDemand] = []
        holding_cost = planned_short_cost = corrective_short_cost = safety_cost = 0.0
        for (part, loc), inv in inventory_by_key.items():
            opening = int(inv.initial_on_hand_units)
            for day in range(horizon):
                regular_receipts = 0
                for order in first_orders:
                    if order.part_id != part or order.location_id != loc:
                        continue
                    shock = shock_by_scenario[sid].get((order.supplier_id, order.order_day_index))
                    outcome = "on_time" if shock is None else shock.outcome
                    if outcome == "failed":
                        continue
                    delay = 0 if shock is None or outcome == "on_time" else int(shock.delay_days)
                    if order.order_day_index + int(next(o for o in model.regular_supplier_options if o.supplier_id == order.supplier_id and o.part_id == part and o.location_id == loc).lead_time_days) + delay == day:
                        regular_receipts += order.quantity_units
                emergency_receipts = sum(o.quantity_units for o in emergency_orders if o.part_id == part and o.location_id == loc and o.arrival_day_index == day)
                pd = int(planned_by_key_day.get((part, loc, day), 0))
                cd = int(corrective_by_scenario_key_day.get((sid, part, loc, day), 0))
                pu = int(round(x[unmet_planned_idx[(sid, part, loc, day)]])) if (sid, part, loc, day) in unmet_planned_idx else 0
                cu = int(round(x[unmet_corrective_idx[(sid, part, loc, day)]])) if (sid, part, loc, day) in unmet_corrective_idx else 0
                closing = int(round(x[closing_idx[(sid, part, loc, day)]]))
                safety_short = int(round(x[safety_short_idx[(sid, part, loc, day)]]))
                inventory_projection.append(StochasticInventoryDay(
                    scenario_id=sid, part_id=part, location_id=loc, day_index=day,
                    opening_units=opening, regular_receipts_units=regular_receipts,
                    emergency_receipts_units=emergency_receipts,
                    planned_demand_units=pd, planned_unmet_units=pu,
                    corrective_demand_units=cd, corrective_unmet_units=cu,
                    closing_units=closing, safety_stock_units=int(inv.safety_stock_units),
                    safety_stock_shortfall_units=safety_short,
                ))
                factor_h = _discount(rate, day + 1)
                holding_cost += closing * float(inv.holding_cost_per_unit_day_toman) * factor_h
                safety_cost += safety_short * float(model.safety_stock_shortfall_penalty_per_unit_toman) * factor_h
                if pd and pu:
                    c = pu * float(model.planned_part_shortage_penalty_per_unit_toman) * _discount(rate, day)
                    planned_short_cost += c
                    unmet_rows.append(StochasticUnmetSpareDemand(
                        scenario_id=sid, part_id=part, location_id=loc, day_index=day,
                        demand_type="planned_maintenance", demand_units=pd, unmet_units=pu, shortage_cost_npv_toman=c,
                    ))
                if cd and cu:
                    c = cu * float(model.corrective_part_shortage_penalty_per_unit_toman) * _discount(rate, day)
                    corrective_short_cost += c
                    unmet_rows.append(StochasticUnmetSpareDemand(
                        scenario_id=sid, part_id=part, location_id=loc, day_index=day,
                        demand_type="corrective", demand_units=cd, unmet_units=cu, shortage_cost_npv_toman=c,
                    ))
                opening = closing
        recourse = emergency_cost + holding_cost + planned_short_cost + corrective_short_cost + safety_cost
        scenario_costs[sid] = recourse
        expected_recourse += float(scen.probability) * recourse
        scenario_results.append(StochasticSpareScenarioResult(
            scenario_id=sid, probability=float(scen.probability), recourse_cost_npv_toman=recourse,
            emergency_procurement_cost_npv_toman=emergency_cost,
            inventory_holding_cost_npv_toman=holding_cost,
            planned_shortage_cost_npv_toman=planned_short_cost,
            corrective_shortage_cost_npv_toman=corrective_short_cost,
            safety_stock_shortfall_cost_npv_toman=safety_cost,
            emergency_orders=emergency_orders, inventory_projection=inventory_projection,
            unmet_spare_demands=unmet_rows,
        ))
    cvar_value = _weighted_cvar(
        [(float(s.probability), scenario_costs[s.scenario_id]) for s in scenarios], alpha,
    )
    total_obj = fixed_maintenance_cost + float(result.fun)
    status = "optimal" if result.status == 0 else ("time_limit" if result.status == 1 else "solver_error")
    limitations = _LIMITATIONS
    return StochasticSparePlanningResult(
        scenario_id=model.scenario_id, horizon_days=horizon, termination_status=status,
        objective_total_system_cost_npv_toman=max(0.0, total_obj),
        fixed_preventive_plan_cost_npv_toman=fixed_maintenance_cost,
        first_stage_regular_procurement_cost_npv_toman=first_stage_cost,
        expected_recourse_cost_npv_toman=expected_recourse,
        cvar_recourse_cost_npv_toman=cvar_value,
        risk_aversion_lambda=lam, cvar_confidence_level=alpha,
        first_stage_regular_orders=first_orders, scenario_results=scenario_results,
        mip_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None,
        solver_message=str(result.message), data_provenance=model.data_provenance,
        data_provenance_note=model.data_provenance_note,
        input_hash=stable_payload_hash(model.model_dump(mode="json")), limitations=limitations,
        run_metadata=build_run_metadata(
            "two_stage_stochastic_spare_parts_planning_milp",
            "optimal over the declared first-stage order variables and scenario-recourse inventory/expedite variables" if status == "optimal" else "feasible incumbent; optimality not proven",
            assumptions=_ASSUMPTIONS, limitations=limitations,
            input_payload=model.model_dump(mode="json"),
            config_payload={"solver": "scipy.optimize.milp", "time_limit_seconds": float(model.time_limit_seconds), "risk_aversion_lambda": lam, "cvar_confidence_level": alpha},
            solver_name="scipy.optimize.milp", termination_status=status,
            solver_gap=(float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None),
            time_limit_seconds=float(model.time_limit_seconds), model_version="0.23.0", input_contract_version="0.23.0",
        ),
    )


_LIMITATIONS = [
    "Two-stage recourse assumes the complete uncertainty scenario is revealed before any recourse decision; daily within-scenario non-anticipativity is not enforced.",
    "Emergency supplier delivery is assumed dependable at its declared lead time; no emergency-supplier disruption or partial fill is modeled.",
    "Regular orders are paid in full even when the scenario records a failed delivery; refunds, claims and cancellation are not modeled.",
    "Spare parts cannot be transferred between locations in this release.",
    "The preventive-maintenance plan is fixed first-stage; maintenance rescheduling after scenario revelation is not optimized.",
    "Scenario probabilities and corrective demand/delivery shocks are analyst inputs, not automatically estimated market probabilities.",
]
_ASSUMPTIONS = [
    "First-stage regular spare orders are shared across all uncertainty scenarios.",
    "A missing supplier shock means the regular supplier delivers on its nominal lead time.",
    "Delayed deliveries add the declared integer number of days; failed deliveries generate no receipts within the planning horizon.",
    "Scenario recourse decisions may use full scenario information (two-stage perfect-information recourse).",
    "Emergency suppliers are available at declared cost and lead time, subject to shared daily supplier capacity.",
    "Maintenance part demand is fixed from the selected preventive-maintenance plan and is consumed on the scheduled day.",
    "Unmet planned/corrective spare demand is represented explicitly and incurs separate penalties.",
    "Inventory quantities and order quantities are integer; receipts arrive at the start of the arrival day.",
]
