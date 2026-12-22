"""Multistage stochastic spare-parts planning on an explicit scenario tree.

Each information node has exactly one set of order/recourse decisions. Nodes
share parent inventory and decisions by construction, enforcing
non-anticipativity without duplicating scenario-indexed decisions. Events on a
node are observed at the start of that day; decisions at that node may react to
them, but cannot use events from descendants.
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
    MaintenancePartRequirement, SparePartInventory, SparePartSupplierOption,
)
from mepo.economics.stochastic_spares import CorrectiveSpareDemand, EmergencySpareSupplierOption, _weighted_cvar
from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata, stable_payload_hash


class TreeSupplierDeliveryShock(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    supplier_id: str = Field(min_length=1)
    outcome: Literal["on_time", "delayed", "failed"] = "on_time"
    delay_days: StrictInt = Field(default=0, ge=0, le=3650)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_shock(self):
        if not self.supplier_id.strip() or not self.source_note.strip():
            raise ValueError("supplier_id and source_note must be non-blank")
        if self.outcome == "delayed" and self.delay_days < 1:
            raise ValueError("delayed shock requires delay_days >= 1")
        if self.outcome != "delayed" and self.delay_days != 0:
            raise ValueError("delay_days must be zero unless outcome is delayed")
        return self


class ExistingSparePurchaseOrder(BaseModel):
    """A purchase order issued before the current rolling-horizon root."""
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    order_id: str = Field(min_length=1)
    order_type: Literal["regular", "emergency"]
    supplier_id: str = Field(min_length=1)
    part_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    quantity_units: StrictInt = Field(gt=0)
    nominal_arrival_day_index: StrictInt = Field(ge=0, le=3650)
    status: Literal["pending", "delayed", "failed"] = "pending"
    expected_arrival_day_index: StrictInt | None = Field(default=None, ge=0, le=3650)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_order(self):
        if not all(x.strip() for x in (self.order_id, self.supplier_id, self.part_id, self.location_id, self.source_note)):
            raise ValueError("open-order IDs, supplier, part, location and source_note must be non-blank")
        if self.status == "failed":
            if self.expected_arrival_day_index is not None:
                raise ValueError("failed open orders must not have an expected arrival day")
        else:
            if self.expected_arrival_day_index is None:
                raise ValueError("pending/delayed open orders require expected_arrival_day_index")
            if self.status == "pending" and self.expected_arrival_day_index != self.nominal_arrival_day_index:
                raise ValueError("pending open orders must retain the nominal expected arrival day")
            if self.status == "delayed" and self.expected_arrival_day_index <= self.nominal_arrival_day_index:
                raise ValueError("delayed open orders must have an expected arrival after the nominal day")
        if self.order_type == "emergency" and self.status == "delayed":
            raise ValueError("emergency suppliers are assumed dependable; delayed status is not supported for open emergency orders")
        return self


class SpareScenarioTreeNode(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    node_id: str = Field(min_length=1)
    day_index: StrictInt = Field(ge=0)
    parent_node_id: str | None = None
    conditional_probability: UnitInterval = 1.0
    corrective_demands: list[CorrectiveSpareDemand] = Field(default_factory=list)
    supplier_delivery_shocks: list[TreeSupplierDeliveryShock] = Field(default_factory=list)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_node(self):
        if not self.node_id.strip() or not self.source_note.strip():
            raise ValueError("node_id and source_note must be non-blank")
        if any(x.day_index != self.day_index for x in self.corrective_demands):
            raise ValueError("corrective demand day_index must equal its information-node day")
        demand_ids = [x.demand_id for x in self.corrective_demands]
        if len(demand_ids) != len(set(demand_ids)):
            raise ValueError("corrective demand IDs must be unique within a node")
        supplier_ids = [x.supplier_id for x in self.supplier_delivery_shocks]
        if len(supplier_ids) != len(set(supplier_ids)):
            raise ValueError("a supplier can have only one delivery shock per information node")
        return self


class MultistageSparePlanningScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    scenario_id: str = Field(min_length=1)
    horizon_days: StrictInt = Field(gt=0, le=3650)
    annual_discount_rate: UnitInterval = 0.0
    nodes: list[SpareScenarioTreeNode] = Field(min_length=1, max_length=2000)
    maintenance_plan: PreventiveMaintenancePlan | None = None
    planned_part_requirements: list[MaintenancePartRequirement] = Field(default_factory=list)
    initial_open_orders: list[ExistingSparePurchaseOrder] = Field(default_factory=list)
    inventories: list[SparePartInventory] = Field(min_length=1)
    regular_supplier_options: list[SparePartSupplierOption] = Field(default_factory=list)
    emergency_supplier_options: list[EmergencySpareSupplierOption] = Field(default_factory=list)
    planned_part_shortage_penalty_per_unit_toman: NonNegativeFinite = 250_000.0
    corrective_part_shortage_penalty_per_unit_toman: NonNegativeFinite = 500_000.0
    safety_stock_shortfall_penalty_per_unit_toman: NonNegativeFinite = 25_000.0
    risk_aversion_lambda: NonNegativeFinite = 0.0
    cvar_confidence_level: float = Field(default=0.90, gt=0.0, lt=1.0)
    time_limit_seconds: PositiveFinite = 30.0
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_tree_and_inputs(self):
        if not self.scenario_id.strip() or not self.data_provenance_note.strip():
            raise ValueError("scenario_id and provenance note must be non-blank")
        if self.maintenance_plan is not None and self.maintenance_plan.horizon_days != self.horizon_days:
            raise ValueError("maintenance plan horizon must match multistage spare horizon")
        if self.planned_part_requirements and self.maintenance_plan is None:
            raise ValueError("planned part requirements require a fixed preventive maintenance plan")
        if self.maintenance_plan is not None:
            decisions = {x.task_id: x for x in self.maintenance_plan.decisions}
            for req in self.planned_part_requirements:
                decision = decisions.get(req.task_id)
                if decision is None or decision.status != "scheduled" or decision.selected_day_index is None:
                    raise ValueError(f"planned part requirement {req.task_id!r} must reference a scheduled task")
                if not 0 <= decision.selected_day_index < self.horizon_days:
                    raise ValueError("scheduled maintenance day is outside horizon")
        ids = [x.node_id for x in self.nodes]
        if len(ids) != len(set(ids)):
            raise ValueError("scenario-tree node IDs must be unique")
        by_id = {x.node_id: x for x in self.nodes}
        roots = [x for x in self.nodes if x.parent_node_id is None]
        if len(roots) != 1:
            raise ValueError("scenario tree must contain exactly one root")
        root = roots[0]
        if root.day_index != 0 or abs(float(root.conditional_probability) - 1.0) > 1e-9:
            raise ValueError("root must be day 0 with conditional_probability=1")
        children: dict[str, list[SpareScenarioTreeNode]] = defaultdict(list)
        for node in self.nodes:
            if node.day_index >= self.horizon_days:
                raise ValueError(f"node {node.node_id!r} falls outside horizon")
            if node.parent_node_id is not None:
                parent = by_id.get(node.parent_node_id)
                if parent is None:
                    raise ValueError(f"unknown parent node {node.parent_node_id!r}")
                if node.day_index != parent.day_index + 1:
                    raise ValueError("scenario-tree edges must advance exactly one day")
                if float(node.conditional_probability) <= 0:
                    raise ValueError("non-root conditional probabilities must be positive")
                children[parent.node_id].append(node)
        for node in self.nodes:
            if children[node.node_id]:
                total = sum(float(x.conditional_probability) for x in children[node.node_id])
                if abs(total - 1.0) > 1e-8:
                    raise ValueError(f"child probabilities of node {node.node_id!r} must sum to 1")
            elif node.day_index != self.horizon_days - 1:
                raise ValueError("every leaf must terminate on the final horizon day")
        # Parent links are day-increasing, so the single-root condition and
        # parent existence establish connectivity; verify every node reaches root.
        for node in self.nodes:
            cur = node
            seen = set()
            while cur.parent_node_id is not None:
                if cur.node_id in seen:
                    raise ValueError("scenario tree contains a cycle")
                seen.add(cur.node_id)
                cur = by_id[cur.parent_node_id]
            if cur.node_id != root.node_id:
                raise ValueError(f"node {node.node_id!r} is disconnected from root")
        leaves = [x for x in self.nodes if not children[x.node_id]]
        leaf_prob = []
        for leaf in leaves:
            p = 1.0
            cur = leaf
            while cur.parent_node_id is not None:
                p *= float(cur.conditional_probability)
                cur = by_id[cur.parent_node_id]
            leaf_prob.append(p)
        if abs(sum(leaf_prob) - 1.0) > 1e-8:
            raise ValueError("unconditional probabilities of scenario-tree leaves must sum to 1")
        inv_keys = [(x.part_id, x.location_id) for x in self.inventories]
        if len(inv_keys) != len(set(inv_keys)):
            raise ValueError("inventory must contain one row per part/location")
        inv_set = set(inv_keys)
        open_ids = [x.order_id for x in self.initial_open_orders]
        if len(open_ids) != len(set(open_ids)):
            raise ValueError("initial open purchase-order IDs must be unique")
        part_loc = {(x.part_id, x.location_id) for x in self.planned_part_requirements}
        part_loc |= {(x.part_id, x.location_id) for x in self.initial_open_orders}
        part_loc |= {(d.part_id, d.location_id) for n in self.nodes for d in n.corrective_demands}
        part_loc |= {(x.part_id, x.location_id) for x in self.regular_supplier_options}
        part_loc |= {(x.part_id, x.location_id) for x in self.emergency_supplier_options}
        missing = part_loc - inv_set
        if missing:
            raise ValueError(f"spare requirements/demands/suppliers lack inventory rows: {sorted(missing)[:8]}")
        regular_ids = {x.supplier_id for x in self.regular_supplier_options}
        emergency_ids = {x.supplier_id for x in self.emergency_supplier_options}
        if regular_ids & emergency_ids:
            raise ValueError("regular and emergency supplier IDs must be disjoint")
        for label, options in (("regular", self.regular_supplier_options), ("emergency", self.emergency_supplier_options)):
            keys = [(x.supplier_id, x.part_id, x.location_id) for x in options]
            if len(keys) != len(set(keys)):
                raise ValueError(f"duplicate {label} supplier/part/location options")
            caps: dict[str, set[int]] = defaultdict(set)
            for x in options:
                caps[x.supplier_id].add(int(x.supplier_daily_capacity_units))
            if any(len(v) != 1 for v in caps.values()):
                raise ValueError(f"{label} supplier daily capacity must be consistent across SKUs")
        known_regular_shock_suppliers = regular_ids | {
            x.supplier_id for x in self.initial_open_orders if x.order_type == "regular" and x.status == "pending"
        }
        for node in self.nodes:
            for shock in node.supplier_delivery_shocks:
                if shock.supplier_id not in known_regular_shock_suppliers:
                    raise ValueError(f"tree shock references unknown regular supplier {shock.supplier_id!r}")
        return self


class MultistageOrderDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision_type: Literal["regular", "emergency"]
    information_node_id: str
    order_day_index: StrictInt = Field(ge=0)
    supplier_id: str
    part_id: str
    location_id: str
    nominal_arrival_day_index: StrictInt = Field(ge=0)
    quantity_units: StrictInt = Field(gt=0)
    unit_cost_toman: NonNegativeFinite
    fixed_order_cost_toman: NonNegativeFinite
    order_cost_npv_toman: NonNegativeFinite
    source_note: str


class MultistageInventoryNodeProjection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    node_id: str
    parent_node_id: str | None
    day_index: StrictInt = Field(ge=0)
    node_probability: UnitInterval
    part_id: str
    location_id: str
    opening_units: StrictInt = Field(ge=0)
    regular_receipts_units: StrictInt = Field(ge=0)
    emergency_receipts_units: StrictInt = Field(ge=0)
    regular_in_transit_units: StrictInt = Field(ge=0)
    emergency_in_transit_units: StrictInt = Field(ge=0)
    planned_demand_units: StrictInt = Field(ge=0)
    planned_unmet_units: StrictInt = Field(ge=0)
    corrective_demand_units: StrictInt = Field(ge=0)
    corrective_unmet_units: StrictInt = Field(ge=0)
    closing_units: StrictInt = Field(ge=0)
    safety_stock_units: StrictInt = Field(ge=0)
    safety_stock_shortfall_units: StrictInt = Field(ge=0)


class MultistageNodeCost(BaseModel):
    model_config = ConfigDict(extra="forbid")
    node_id: str
    day_index: StrictInt = Field(ge=0)
    node_probability: UnitInterval
    regular_procurement_cost_npv_toman: NonNegativeFinite
    emergency_procurement_cost_npv_toman: NonNegativeFinite
    holding_cost_npv_toman: NonNegativeFinite
    planned_shortage_cost_npv_toman: NonNegativeFinite
    corrective_shortage_cost_npv_toman: NonNegativeFinite
    safety_stock_shortfall_cost_npv_toman: NonNegativeFinite
    total_node_cost_npv_toman: NonNegativeFinite


class MultistageLeafCost(BaseModel):
    model_config = ConfigDict(extra="forbid")
    leaf_node_id: str
    probability: UnitInterval
    total_path_cost_npv_toman: NonNegativeFinite


class MultistageSparePlanningResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_name: str = "multistage_stochastic_spare_parts_scenario_tree_milp"
    model_version: str = "0.24.0"
    scenario_id: str
    horizon_days: StrictInt
    termination_status: Literal["optimal", "time_limit", "infeasible", "solver_error"]
    objective_total_system_cost_npv_toman: NonNegativeFinite | None
    fixed_preventive_plan_cost_npv_toman: NonNegativeFinite
    expected_path_cost_npv_toman: NonNegativeFinite | None
    cvar_path_cost_npv_toman: NonNegativeFinite | None
    risk_aversion_lambda: NonNegativeFinite
    cvar_confidence_level: float
    orders: list[MultistageOrderDecision]
    open_orders_carried_forward: list[ExistingSparePurchaseOrder]
    inventory_projection: list[MultistageInventoryNodeProjection]
    node_costs: list[MultistageNodeCost]
    leaf_costs: list[MultistageLeafCost]
    node_probabilities: dict[str, float]
    non_anticipativity_enforced_by: str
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


def solve_multistage_spare_planning(scenario: MultistageSparePlanningScenario | dict) -> MultistageSparePlanningResult:
    model = scenario if isinstance(scenario, MultistageSparePlanningScenario) else MultistageSparePlanningScenario.model_validate(scenario)
    nodes = {x.node_id: x for x in model.nodes}
    children: dict[str, list[str]] = defaultdict(list)
    for node in model.nodes:
        if node.parent_node_id is not None:
            children[node.parent_node_id].append(node.node_id)
    roots = [x.node_id for x in model.nodes if x.parent_node_id is None]
    root_id = roots[0]
    ordered_nodes = sorted(model.nodes, key=lambda x: (x.day_index, x.node_id))
    paths: dict[str, list[str]] = {}
    node_prob: dict[str, float] = {root_id: 1.0}
    for node in ordered_nodes:
        if node.parent_node_id is not None:
            node_prob[node.node_id] = node_prob[node.parent_node_id] * float(node.conditional_probability)
        path = []
        cur = node
        while True:
            path.append(cur.node_id)
            if cur.parent_node_id is None:
                break
            cur = nodes[cur.parent_node_id]
        paths[node.node_id] = list(reversed(path))
    leaves = [x.node_id for x in ordered_nodes if not children[x.node_id]]

    inv_by_key = {(x.part_id, x.location_id): x for x in model.inventories}
    fixed_preventive_cost = (
        float(model.maintenance_plan.objective_total_expected_cost_npv_toman or 0.0)
        if model.maintenance_plan is not None else 0.0
    )
    planned_by_key_day: dict[tuple[str, str, int], int] = defaultdict(int)
    if model.maintenance_plan is not None:
        decision_by_task = {x.task_id: x for x in model.maintenance_plan.decisions}
        for req in model.planned_part_requirements:
            day = decision_by_task[req.task_id].selected_day_index
            if day is not None:
                planned_by_key_day[(req.part_id, req.location_id, int(day))] += int(req.quantity_units)
    corrective_by_node_key: dict[tuple[str, str, str], int] = defaultdict(int)
    for node in model.nodes:
        for demand in node.corrective_demands:
            corrective_by_node_key[(node.node_id, demand.part_id, demand.location_id)] += int(demand.quantity_units)

    vars_ = _Vars()
    # A distinct variable exists once per information node. This is the
    # non-anticipativity mechanism: descendants inherit parent state, never
    # duplicate a parent decision per leaf scenario.
    order_q: dict[tuple[str, str, int], int] = {}
    order_y: dict[tuple[str, str, int], int] = {}
    order_meta: dict[tuple[str, str, int], tuple[str, int]] = {}
    node_cost_terms: dict[str, dict[int, float]] = {n.node_id: defaultdict(float) for n in model.nodes}
    for node in ordered_nodes:
        nid = node.node_id
        pnode = node_prob[nid]
        for typ, options in (("regular", model.regular_supplier_options), ("emergency", model.emergency_supplier_options)):
            for oi, opt in enumerate(options):
                if node.day_index + int(opt.lead_time_days) >= model.horizon_days:
                    continue
                key = (typ, nid, oi)
                cost_coeff = float(opt.unit_cost_toman) * _discount(float(model.annual_discount_rate), node.day_index)
                fixed_coeff = float(opt.fixed_order_cost_toman) * _discount(float(model.annual_discount_rate), node.day_index)
                q = vars_.add(ub=int(opt.maximum_order_quantity), integer=True, cost=pnode * cost_coeff)
                y = vars_.add(ub=1, integer=True, cost=pnode * fixed_coeff)
                order_q[key] = q; order_y[key] = y
                order_meta[key] = (typ, oi)
                node_cost_terms[nid][q] += cost_coeff
                node_cost_terms[nid][y] += fixed_coeff

    closing_idx: dict[tuple[str, str, str], int] = {}
    safety_idx: dict[tuple[str, str, str], int] = {}
    unmet_planned_idx: dict[tuple[str, str, str], int] = {}
    unmet_corrective_idx: dict[tuple[str, str, str], int] = {}
    for node in ordered_nodes:
        nid = node.node_id; pnode = node_prob[nid]
        for (part, loc), inv in inv_by_key.items():
            c = vars_.add(integer=True, cost=pnode * float(inv.holding_cost_per_unit_day_toman) * _discount(float(model.annual_discount_rate), node.day_index + 1))
            closing_idx[(nid, part, loc)] = c
            safety_idx[(nid, part, loc)] = vars_.add(ub=int(inv.safety_stock_units), integer=True,
                cost=pnode * float(model.safety_stock_shortfall_penalty_per_unit_toman) * _discount(float(model.annual_discount_rate), node.day_index + 1))
            pd = planned_by_key_day.get((part, loc, node.day_index), 0)
            cd = corrective_by_node_key.get((nid, part, loc), 0)
            if pd:
                unmet_planned_idx[(nid, part, loc)] = vars_.add(ub=pd, integer=True,
                    cost=pnode * float(model.planned_part_shortage_penalty_per_unit_toman) * _discount(float(model.annual_discount_rate), node.day_index))
            if cd:
                unmet_corrective_idx[(nid, part, loc)] = vars_.add(ub=cd, integer=True,
                    cost=pnode * float(model.corrective_part_shortage_penalty_per_unit_toman) * _discount(float(model.annual_discount_rate), node.day_index))
            disc_day = _discount(float(model.annual_discount_rate), node.day_index + 1)
            node_cost_terms[nid][c] += float(inv.holding_cost_per_unit_day_toman) * disc_day
            node_cost_terms[nid][safety_idx[(nid, part, loc)]] += float(model.safety_stock_shortfall_penalty_per_unit_toman) * disc_day
            if pd:
                node_cost_terms[nid][unmet_planned_idx[(nid, part, loc)]] += float(model.planned_part_shortage_penalty_per_unit_toman) * _discount(float(model.annual_discount_rate), node.day_index)
            if cd:
                node_cost_terms[nid][unmet_corrective_idx[(nid, part, loc)]] += float(model.corrective_part_shortage_penalty_per_unit_toman) * _discount(float(model.annual_discount_rate), node.day_index)

    row_terms: list[dict[int, float]] = []
    row_lbs: list[float] = []
    row_ubs: list[float] = []
    def add_row(terms: dict[int, float], lb=-np.inf, ub=np.inf):
        row_terms.append({k: v for k, v in terms.items() if abs(v) > 1e-12})
        row_lbs.append(float(lb)); row_ubs.append(float(ub))

    # Order activation and supplier capacity are enforced within each shared
    # information node. Mutually exclusive branches do not consume capacity
    # simultaneously; they are separate conditional futures.
    for key, q in order_q.items():
        typ, nid, oi = key
        opt = (model.regular_supplier_options if typ == "regular" else model.emergency_supplier_options)[oi]
        y = order_y[key]
        add_row({q: 1.0, y: -float(opt.maximum_order_quantity)}, ub=0.0)
        add_row({q: 1.0, y: -float(opt.minimum_order_quantity)}, lb=0.0)
    for node in ordered_nodes:
        nid = node.node_id
        for typ, options in (("regular", model.regular_supplier_options), ("emergency", model.emergency_supplier_options)):
            for supplier_id in sorted({x.supplier_id for x in options}):
                terms = {}
                for (t, n, oi), q in order_q.items():
                    if t == typ and n == nid and options[oi].supplier_id == supplier_id:
                        terms[q] = 1.0
                if terms:
                    cap = next(x.supplier_daily_capacity_units for x in options if x.supplier_id == supplier_id)
                    add_row(terms, ub=float(cap))

    # Delivery shock on a node day applies to regular-supplier orders whose
    # nominal arrival is that day. Its realization is inherited by descendants.
    regular_options_by_key: dict[tuple[str, str], list[int]] = defaultdict(list)
    emergency_options_by_key: dict[tuple[str, str], list[int]] = defaultdict(list)
    for oi, opt in enumerate(model.regular_supplier_options):
        regular_options_by_key[(opt.part_id, opt.location_id)].append(oi)
    for oi, opt in enumerate(model.emergency_supplier_options):
        emergency_options_by_key[(opt.part_id, opt.location_id)].append(oi)

    def regular_effective_arrival(order_node_id: str, option, current_node_id: str) -> int | None:
        nominal = nodes[order_node_id].day_index + int(option.lead_time_days)
        if nominal >= model.horizon_days or nominal > nodes[current_node_id].day_index:
            return None
        path_to_current = paths[current_node_id]
        reveal_node_id = next((pid for pid in path_to_current if nodes[pid].day_index == nominal), None)
        if reveal_node_id is None:
            return None
        reveal_node = nodes[reveal_node_id]
        shock = next((s for s in reveal_node.supplier_delivery_shocks if s.supplier_id == option.supplier_id), None)
        if shock is None or shock.outcome == "on_time":
            return nominal
        if shock.outcome == "failed":
            return None
        return nominal + int(shock.delay_days)


    def existing_open_order_arrival(open_order: ExistingSparePurchaseOrder, current_node_id: str) -> int | None:
        if open_order.status == "failed":
            return None
        if open_order.status == "delayed":
            return int(open_order.expected_arrival_day_index)
        # A pending regular order is exposed to a supplier shock only on its
        # nominal arrival-day information node. Pending emergency orders are
        # deterministic under the declared dependable-emergency assumption.
        nominal = int(open_order.nominal_arrival_day_index)
        if open_order.order_type == "emergency":
            return int(open_order.expected_arrival_day_index)
        if nominal > nodes[current_node_id].day_index:
            return nominal
        path_to_current = paths[current_node_id]
        reveal_node_id = next((pid for pid in path_to_current if nodes[pid].day_index == nominal), None)
        if reveal_node_id is None:
            return nominal
        shock = next((s for s in nodes[reveal_node_id].supplier_delivery_shocks if s.supplier_id == open_order.supplier_id), None)
        if shock is None or shock.outcome == "on_time":
            return nominal
        if shock.outcome == "failed":
            return None
        return nominal + int(shock.delay_days)

    for node in ordered_nodes:
        nid = node.node_id; path = paths[nid]
        for (part, loc), inv in inv_by_key.items():
            terms: dict[int, float] = {closing_idx[(nid, part, loc)]: 1.0}
            if node.parent_node_id is None:
                rhs = float(inv.initial_on_hand_units)
            else:
                terms[closing_idx[(node.parent_node_id, part, loc)]] = -1.0
                rhs = 0.0
            open_order_receipts = sum(
                int(o.quantity_units) for o in model.initial_open_orders
                if (o.part_id, o.location_id) == (part, loc)
                and existing_open_order_arrival(o, node.node_id) == node.day_index
            )
            rhs += float(open_order_receipts)
            planned_d = planned_by_key_day.get((part, loc, node.day_index), 0)
            corrective_d = corrective_by_node_key.get((nid, part, loc), 0)
            for order_node_id in path:
                for oi in regular_options_by_key.get((part, loc), []):
                    opt = model.regular_supplier_options[oi]
                    q = order_q.get(("regular", order_node_id, oi))
                    if q is not None and regular_effective_arrival(order_node_id, opt, nid) == node.day_index:
                        terms[q] = terms.get(q, 0.0) - 1.0
                for oi in emergency_options_by_key.get((part, loc), []):
                    opt = model.emergency_supplier_options[oi]
                    q = order_q.get(("emergency", order_node_id, oi))
                    if q is not None and nodes[order_node_id].day_index + int(opt.lead_time_days) == node.day_index:
                        terms[q] = terms.get(q, 0.0) - 1.0
            if planned_d:
                terms[unmet_planned_idx[(nid, part, loc)]] = -1.0
            if corrective_d:
                terms[unmet_corrective_idx[(nid, part, loc)]] = -1.0
            add_row(terms, lb=-float(planned_d + corrective_d) + rhs, ub=-float(planned_d + corrective_d) + rhs)
            # safety shortfall >= safety stock - closing
            add_row({closing_idx[(nid, part, loc)]: 1.0, safety_idx[(nid, part, loc)]: 1.0},
                    lb=float(inv.safety_stock_units))

    # Expected-value objective already weights every node's stage costs by
    # its unconditional probability. Add path-wise CVaR as a separate term.
    lam = float(model.risk_aversion_lambda); alpha = float(model.cvar_confidence_level)
    leaf_prob: dict[str, float] = {leaf: node_prob[leaf] for leaf in leaves}
    eta_idx = None; xi_idx: dict[str, int] = {}
    if lam > 0:
        eta_idx = vars_.add(lb=0.0, ub=np.inf, integer=False, cost=lam)
        for leaf in leaves:
            xi_idx[leaf] = vars_.add(lb=0.0, ub=np.inf, integer=False,
                                     cost=lam * leaf_prob[leaf] / (1.0 - alpha))
        for leaf in leaves:
            path_terms = {}
            for nid in paths[leaf]:
                for vidx, coeff in node_cost_terms[nid].items():
                    path_terms[vidx] = path_terms.get(vidx, 0.0) + coeff
            path_terms[eta_idx] = -1.0
            path_terms[xi_idx[leaf]] = -1.0
            add_row(path_terms, ub=-fixed_preventive_cost)

    matrix_rows, matrix_cols, matrix_vals = [], [], []
    for r, terms in enumerate(row_terms):
        for c, value in terms.items():
            matrix_rows.append(r); matrix_cols.append(c); matrix_vals.append(value)
    A = coo_matrix((matrix_vals, (matrix_rows, matrix_cols)), shape=(len(row_terms), len(vars_.lb))).tocsr()
    result = milp(
        c=np.asarray(vars_.cost, dtype=float), integrality=np.asarray(vars_.integrality, dtype=int),
        bounds=Bounds(np.asarray(vars_.lb), np.asarray(vars_.ub)),
        constraints=LinearConstraint(A, np.asarray(row_lbs), np.asarray(row_ubs)),
        options={"time_limit": float(model.time_limit_seconds), "mip_rel_gap": 1e-9},
    )
    status = "optimal" if result.status == 0 else ("time_limit" if result.status == 1 else ("infeasible" if result.status == 2 else "solver_error"))
    if result.x is None:
        return MultistageSparePlanningResult(
            scenario_id=model.scenario_id, horizon_days=model.horizon_days, termination_status=status,
            objective_total_system_cost_npv_toman=None, fixed_preventive_plan_cost_npv_toman=fixed_preventive_cost,
            expected_path_cost_npv_toman=None,
            cvar_path_cost_npv_toman=None, risk_aversion_lambda=lam, cvar_confidence_level=alpha,
            orders=[], open_orders_carried_forward=model.initial_open_orders,
            inventory_projection=[], node_costs=[], leaf_costs=[], node_probabilities=node_prob,
            non_anticipativity_enforced_by="one decision-variable set per information-tree node; parent decisions inherited by descendants",
            mip_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None,
            solver_message=str(result.message), data_provenance=model.data_provenance,
            data_provenance_note=model.data_provenance_note, input_hash=stable_payload_hash(model.model_dump(mode="json")),
            limitations=_LIMITATIONS, run_metadata=build_run_metadata(
                "multistage_stochastic_spare_parts_scenario_tree_milp", "no incumbent returned",
                assumptions=_ASSUMPTIONS, limitations=_LIMITATIONS, input_payload=model.model_dump(mode="json"),
                config_payload={"solver": "scipy.optimize.milp", "time_limit_seconds": float(model.time_limit_seconds)},
                solver_name="scipy.optimize.milp", termination_status=status,
                time_limit_seconds=float(model.time_limit_seconds), model_version="0.24.0", input_contract_version="0.24.0"),
        )

    x = result.x
    orders: list[MultistageOrderDecision] = []
    node_cost_acc: dict[str, dict[str, float]] = {n.node_id: defaultdict(float) for n in model.nodes}
    for key, qidx in order_q.items():
        qty = int(round(x[qidx]))
        if qty <= 0:
            continue
        typ, nid, oi = key
        opt = (model.regular_supplier_options if typ == "regular" else model.emergency_supplier_options)[oi]
        fixed = float(opt.fixed_order_cost_toman) if x[order_y[key]] > 0.5 else 0.0
        total = qty * float(opt.unit_cost_toman) + fixed
        pv = total * _discount(float(model.annual_discount_rate), nodes[nid].day_index)
        orders.append(MultistageOrderDecision(
            decision_type=typ, information_node_id=nid, order_day_index=nodes[nid].day_index,
            supplier_id=opt.supplier_id, part_id=opt.part_id, location_id=opt.location_id,
            nominal_arrival_day_index=nodes[nid].day_index + int(opt.lead_time_days),
            quantity_units=qty, unit_cost_toman=opt.unit_cost_toman,
            fixed_order_cost_toman=fixed, order_cost_npv_toman=pv, source_note=opt.source_note,
        ))
        label = "regular_procurement_cost_npv_toman" if typ == "regular" else "emergency_procurement_cost_npv_toman"
        node_cost_acc[nid][label] += pv

    inventory_rows: list[MultistageInventoryNodeProjection] = []
    for node in ordered_nodes:
        nid = node.node_id; path = paths[nid]
        for (part, loc), inv in inv_by_key.items():
            regular_receipts = emergency_receipts = 0
            regular_pipeline = emergency_pipeline = 0
            for open_order in model.initial_open_orders:
                if (open_order.part_id, open_order.location_id) != (part, loc):
                    continue
                arrival = existing_open_order_arrival(open_order, nid)
                if arrival == node.day_index:
                    if open_order.order_type == "regular":
                        regular_receipts += int(open_order.quantity_units)
                    else:
                        emergency_receipts += int(open_order.quantity_units)
                elif arrival is not None and arrival > node.day_index:
                    if open_order.order_type == "regular":
                        regular_pipeline += int(open_order.quantity_units)
                    else:
                        emergency_pipeline += int(open_order.quantity_units)
            for order_node_id in path:
                for oi in regular_options_by_key.get((part, loc), []):
                    q = order_q.get(("regular", order_node_id, oi))
                    if q is None:
                        continue
                    qty = int(round(x[q]))
                    if qty <= 0:
                        continue
                    opt = model.regular_supplier_options[oi]
                    nominal = nodes[order_node_id].day_index + int(opt.lead_time_days)
                    if nominal > node.day_index:
                        # Future supplier status has not yet been revealed.
                        regular_pipeline += qty
                        continue
                    actual = regular_effective_arrival(order_node_id, opt, nid)
                    if actual == node.day_index:
                        regular_receipts += qty
                    elif actual is not None and actual > node.day_index:
                        regular_pipeline += qty
                for oi in emergency_options_by_key.get((part, loc), []):
                    q = order_q.get(("emergency", order_node_id, oi))
                    if q is None:
                        continue
                    qty = int(round(x[q]))
                    if qty <= 0:
                        continue
                    arrival = nodes[order_node_id].day_index + int(model.emergency_supplier_options[oi].lead_time_days)
                    if arrival == node.day_index:
                        emergency_receipts += qty
                    elif arrival > node.day_index:
                        emergency_pipeline += qty
            pd = int(planned_by_key_day.get((part, loc, node.day_index), 0))
            cd = int(corrective_by_node_key.get((nid, part, loc), 0))
            pu = int(round(x[unmet_planned_idx[(nid, part, loc)]])) if (nid, part, loc) in unmet_planned_idx else 0
            cu = int(round(x[unmet_corrective_idx[(nid, part, loc)]])) if (nid, part, loc) in unmet_corrective_idx else 0
            closing = int(round(x[closing_idx[(nid, part, loc)]]))
            safety_short = int(round(x[safety_idx[(nid, part, loc)]]))
            if node.parent_node_id is None:
                opening = int(inv.initial_on_hand_units)
            else:
                opening = int(round(x[closing_idx[(node.parent_node_id, part, loc)]]))
            inventory_rows.append(MultistageInventoryNodeProjection(
                node_id=nid, parent_node_id=node.parent_node_id, day_index=node.day_index,
                node_probability=node_prob[nid], part_id=part, location_id=loc,
                opening_units=opening, regular_receipts_units=regular_receipts,
                emergency_receipts_units=emergency_receipts,
                regular_in_transit_units=regular_pipeline, emergency_in_transit_units=emergency_pipeline,
                planned_demand_units=pd,
                planned_unmet_units=pu, corrective_demand_units=cd, corrective_unmet_units=cu,
                closing_units=closing, safety_stock_units=int(inv.safety_stock_units),
                safety_stock_shortfall_units=safety_short,
            ))
            d1 = _discount(float(model.annual_discount_rate), node.day_index + 1)
            d0 = _discount(float(model.annual_discount_rate), node.day_index)
            node_cost_acc[nid]["holding_cost_npv_toman"] += closing * float(inv.holding_cost_per_unit_day_toman) * d1
            node_cost_acc[nid]["safety_stock_shortfall_cost_npv_toman"] += safety_short * float(model.safety_stock_shortfall_penalty_per_unit_toman) * d1
            node_cost_acc[nid]["planned_shortage_cost_npv_toman"] += pu * float(model.planned_part_shortage_penalty_per_unit_toman) * d0
            node_cost_acc[nid]["corrective_shortage_cost_npv_toman"] += cu * float(model.corrective_part_shortage_penalty_per_unit_toman) * d0

    node_cost_rows: list[MultistageNodeCost] = []
    for node in ordered_nodes:
        c = node_cost_acc[node.node_id]
        values = {name: float(c.get(name, 0.0)) for name in (
            "regular_procurement_cost_npv_toman", "emergency_procurement_cost_npv_toman",
            "holding_cost_npv_toman", "planned_shortage_cost_npv_toman",
            "corrective_shortage_cost_npv_toman", "safety_stock_shortfall_cost_npv_toman")}
        total = sum(values.values())
        node_cost_rows.append(MultistageNodeCost(
            node_id=node.node_id, day_index=node.day_index, node_probability=node_prob[node.node_id],
            total_node_cost_npv_toman=total, **values,
        ))
    node_cost_by_id = {x.node_id: x.total_node_cost_npv_toman for x in node_cost_rows}
    leaf_rows: list[MultistageLeafCost] = []
    for leaf in leaves:
        path_cost = fixed_preventive_cost + sum(node_cost_by_id[nid] for nid in paths[leaf])
        leaf_rows.append(MultistageLeafCost(leaf_node_id=leaf, probability=leaf_prob[leaf], total_path_cost_npv_toman=path_cost))
    expected_cost = sum(x.probability * x.total_path_cost_npv_toman for x in leaf_rows)
    cvar = _weighted_cvar([(x.probability, x.total_path_cost_npv_toman) for x in leaf_rows], alpha)
    objective = expected_cost + lam * cvar
    limitations = _LIMITATIONS
    expected_cost += fixed_preventive_cost
    cvar += fixed_preventive_cost
    objective = expected_cost + lam * cvar
    return MultistageSparePlanningResult(
        scenario_id=model.scenario_id, horizon_days=model.horizon_days, termination_status=status,
        objective_total_system_cost_npv_toman=max(0.0, objective),
        fixed_preventive_plan_cost_npv_toman=fixed_preventive_cost, expected_path_cost_npv_toman=expected_cost,
        cvar_path_cost_npv_toman=cvar, risk_aversion_lambda=lam, cvar_confidence_level=alpha,
        orders=orders, open_orders_carried_forward=model.initial_open_orders,
        inventory_projection=inventory_rows, node_costs=node_cost_rows, leaf_costs=leaf_rows,
        node_probabilities=node_prob,
        non_anticipativity_enforced_by="one decision-variable set per information-tree node; parent decisions inherited by descendants",
        mip_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None,
        solver_message=str(result.message), data_provenance=model.data_provenance,
        data_provenance_note=model.data_provenance_note, input_hash=stable_payload_hash(model.model_dump(mode="json")),
        limitations=_LIMITATIONS, run_metadata=build_run_metadata(
            "multistage_stochastic_spare_parts_scenario_tree_milp",
            "optimal over the declared scenario tree and node-indexed order/inventory decisions" if status == "optimal" else "feasible incumbent; optimality not proven",
            assumptions=_ASSUMPTIONS, limitations=limitations, input_payload=model.model_dump(mode="json"),
            config_payload={"solver": "scipy.optimize.milp", "time_limit_seconds": float(model.time_limit_seconds),
                            "risk_aversion_lambda": lam, "cvar_confidence_level": alpha,
                            "scenario_tree_nodes": len(model.nodes)},
            solver_name="scipy.optimize.milp", termination_status=status,
            solver_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None,
            time_limit_seconds=float(model.time_limit_seconds), model_version="0.24.0", input_contract_version="0.24.0"),
    )


_LIMITATIONS = [
    "The scenario tree is finite and analyst-authored; probabilities and event branches are not estimated automatically.",
    "Supplier shocks are revealed at the nominal arrival-day node and apply to all regular orders from that supplier due that day.",
    "Emergency suppliers are assumed dependable at declared lead times; emergency disruption and partial fills are not modeled.",
    "Preventive maintenance timing is fixed before the tree; maintenance tasks are not dynamically rescheduled by this MILP.",
    "Spare parts cannot be transferred between locations; cross-location inventory pooling is not modeled.",
    "This is a multistage scenario-tree policy optimizer; live rolling-horizon execution requires an external state refresh and a newly solved tree.",
]
_ASSUMPTIONS = [
    "Each node represents information available at the start of its day; its orders can react only to events on its own path up to that node.",
    "Decisions are represented once per information node, enforcing non-anticipativity by construction.",
    "Sibling branches are mutually exclusive futures; supplier daily capacities apply separately within each information node.",
    "Regular order delivery outcomes are observed at their nominal arrival day; delayed receipts arrive after the declared integer delay and failed receipts do not arrive.",
    "Emergency orders arrive deterministically at the declared lead time.",
    "Planned maintenance part requirements are fixed and consumed on the day selected by the fixed maintenance plan.",
    "Corrective demand in a node is revealed at the start of that day and may be addressed by a same-day emergency order only where lead time is zero.",
    "Inventory and order quantities are integer; receipts arrive at the start of the arrival day.",
    "Initial open purchase orders are already committed and paid; their future physical receipts are included but their sunk order cost is excluded from the current planning objective.",
]
