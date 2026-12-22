"""Joint preventive-maintenance scheduling and deterministic spare-parts procurement.

The MILP chooses task day/team assignments, supplier orders and end-of-day
inventory together. Arrivals are available at the start of their arrival day.
This is a deterministic planning model; it does not invent supplier reliability
or stochastic demand for parts.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from mepo.economics.preventive import (
    PreventiveMaintenanceScenario, PreventiveMaintenancePlan,
    PreventiveMaintenanceTaskDecision, _Candidate, _LIMITATIONS,
)
from mepo.schemas import NonNegativeFinite, PositiveFinite, build_run_metadata, stable_payload_hash


class MaintenancePartRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    task_id: str = Field(min_length=1)
    part_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    quantity_units: StrictInt = Field(gt=0)
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_row(self):
        if not all(value.strip() for value in (self.task_id, self.part_id, self.location_id, self.source_note)):
            raise ValueError("task, part, location and source_note must be non-blank")
        return self


class SparePartInventory(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    part_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    initial_on_hand_units: StrictInt = Field(ge=0)
    safety_stock_units: StrictInt = Field(ge=0)
    holding_cost_per_unit_day_toman: NonNegativeFinite = 0.0
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_inventory(self):
        if not self.part_id.strip() or not self.location_id.strip() or not self.source_note.strip():
            raise ValueError("part_id, location_id and source_note must be non-blank")
        if self.safety_stock_units > self.initial_on_hand_units:
            # Replenishment may repair a deficit only from day 0 onward, but
            # start-of-horizon stock below its own safety floor is not treated
            # as a valid baseline state.
            raise ValueError("safety_stock_units cannot exceed initial_on_hand_units")
        return self


class SparePartSupplierOption(BaseModel):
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
        if not all(value.strip() for value in (self.supplier_id, self.part_id, self.location_id, self.source_note)):
            raise ValueError("supplier, part, location and source_note must be non-blank")
        if self.minimum_order_quantity > self.maximum_order_quantity:
            raise ValueError("minimum_order_quantity cannot exceed maximum_order_quantity")
        return self


class SpareAwareMaintenanceScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    maintenance_scenario: PreventiveMaintenanceScenario
    part_requirements: list[MaintenancePartRequirement] = Field(default_factory=list)
    inventories: list[SparePartInventory] = Field(default_factory=list)
    supplier_options: list[SparePartSupplierOption] = Field(default_factory=list)
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_relations(self):
        if not self.data_provenance_note.strip():
            raise ValueError("data_provenance_note must be non-blank")
        task_ids = {task.task_id for task in self.maintenance_scenario.tasks}
        requirement_keys = [(row.task_id, row.part_id, row.location_id) for row in self.part_requirements]
        if len(requirement_keys) != len(set(requirement_keys)):
            raise ValueError("duplicate task/part/location requirements are not allowed; aggregate quantities first")
        unknown_tasks = sorted({row.task_id for row in self.part_requirements} - task_ids)
        if unknown_tasks:
            raise ValueError(f"part requirements reference unknown maintenance tasks: {unknown_tasks[:8]}")
        inventory_keys = [(row.part_id, row.location_id) for row in self.inventories]
        if len(inventory_keys) != len(set(inventory_keys)):
            raise ValueError("inventory must contain one row per part_id/location_id")
        inventory_set = set(inventory_keys)
        missing_inventory = sorted({(row.part_id, row.location_id) for row in self.part_requirements} - inventory_set)
        if missing_inventory:
            raise ValueError(f"part requirements have no matching inventory record: {missing_inventory[:8]}")
        missing_supplier_inventory = sorted({(row.part_id, row.location_id) for row in self.supplier_options} - inventory_set)
        if missing_supplier_inventory:
            raise ValueError(f"supplier options have no matching inventory record: {missing_supplier_inventory[:8]}")
        supplier_keys = [(row.supplier_id, row.part_id, row.location_id) for row in self.supplier_options]
        if len(supplier_keys) != len(set(supplier_keys)):
            raise ValueError("duplicate supplier/part/location options are not allowed")
        supplier_capacity: dict[str, set[int]] = defaultdict(set)
        for row in self.supplier_options:
            supplier_capacity[row.supplier_id].add(row.supplier_daily_capacity_units)
        inconsistent = sorted(supplier for supplier, values in supplier_capacity.items() if len(values) > 1)
        if inconsistent:
            raise ValueError(f"supplier_daily_capacity_units must be consistent across options for supplier(s): {inconsistent}")
        return self


class SparePurchaseOrderDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    supplier_id: str
    part_id: str
    location_id: str
    order_day_index: StrictInt = Field(ge=0)
    arrival_day_index: StrictInt = Field(ge=0)
    quantity_units: StrictInt = Field(gt=0)
    unit_cost_toman: NonNegativeFinite
    fixed_order_cost_toman: NonNegativeFinite
    total_order_cost_toman: NonNegativeFinite
    source_note: str


class SpareInventoryProjection(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    part_id: str
    location_id: str
    day_index: StrictInt = Field(ge=0)
    opening_units: StrictInt = Field(ge=0)
    receipts_units: StrictInt = Field(ge=0)
    maintenance_consumption_units: StrictInt = Field(ge=0)
    closing_units: StrictInt = Field(ge=0)
    safety_stock_units: StrictInt = Field(ge=0)


class SpareAwareMaintenancePlan(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    model_name: str = "joint_preventive_maintenance_and_spare_parts_milp"
    model_version: str = "0.22.0"
    scenario_id: str
    horizon_days: StrictInt
    termination_status: Literal["optimal", "time_limit", "infeasible", "solver_error"]
    objective_total_system_cost_npv_toman: NonNegativeFinite | None
    maintenance_cost_npv_toman: NonNegativeFinite | None
    procurement_purchase_cost_npv_toman: NonNegativeFinite | None
    inventory_holding_cost_npv_toman: NonNegativeFinite | None
    maintenance_plan: PreventiveMaintenancePlan | None
    purchase_orders: list[SparePurchaseOrderDecision]
    inventory_projection: list[SpareInventoryProjection]
    ending_inventory_units: dict[str, int]
    mip_gap: float | None
    solver_message: str
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str
    input_hash: str
    limitations: list[str]
    run_metadata: dict


class _VariableIndex:
    def __init__(self):
        self.lower: list[float] = []
        self.upper: list[float] = []
        self.integrality: list[int] = []
        self.cost: list[float] = []

    def add(self, *, lower: float, upper: float, integer: bool, cost: float) -> int:
        idx = len(self.lower)
        self.lower.append(lower); self.upper.append(upper)
        self.integrality.append(1 if integer else 0); self.cost.append(cost)
        return idx


def solve_spare_aware_maintenance(scenario: SpareAwareMaintenanceScenario | dict) -> SpareAwareMaintenancePlan:
    """Jointly choose task timing/team, part purchases and daily inventory.

    Purchase receipts are available at the start of arrival day. Maintenance
    consumes its required parts on the selected service day. End-of-day stock
    must remain at/above the declared safety stock. All quantities are integer.
    """
    model = scenario if isinstance(scenario, SpareAwareMaintenanceScenario) else SpareAwareMaintenanceScenario.model_validate(scenario)
    base = model.maintenance_scenario
    horizon = int(base.horizon_days)
    team_by_id = {team.team_id: team for team in base.teams}
    task_by_id = {task.task_id: task for task in base.tasks}
    req_by_task: dict[str, list[MaintenancePartRequirement]] = defaultdict(list)
    for req in model.part_requirements:
        req_by_task[req.task_id].append(req)
    inventory_by_key = {(row.part_id, row.location_id): row for row in model.inventories}

    # Candidate maintenance assignments, reusing the exact 0.21 cost and
    # availability evaluation rather than creating a parallel cost formula.
    candidates: list[_Candidate] = []
    candidates_by_task: dict[str, list[int]] = defaultdict(list)
    for task_index, task in enumerate(base.tasks):
        for day in range(int(task.earliest_day_index), int(task.latest_day_index) + 1):
            for team in base.teams:
                if task.required_skill not in team.skills:
                    continue
                if float(task.duration_hours) > float(team.daily_capacity_hours[day]) + 1e-9:
                    continue
                if float(team.shift_start_hour) + float(task.duration_hours) > 24.0 + 1e-9:
                    continue
                candidate = _Candidate(
                    task_index=task_index, task=task, team=team, day=day,
                    horizon_days=horizon, annual_discount_rate=float(base.annual_discount_rate),
                )
                if task.minimum_expected_availability_fraction is not None and candidate.availability + 1e-9 < float(task.minimum_expected_availability_fraction):
                    continue
                candidates_by_task[task.task_id].append(len(candidates)); candidates.append(candidate)
        if not task.mandatory:
            candidate = _Candidate(
                task_index=task_index, task=task, team=None, day=None,
                horizon_days=horizon, annual_discount_rate=float(base.annual_discount_rate),
            )
            if task.minimum_expected_availability_fraction is None or candidate.availability + 1e-9 >= float(task.minimum_expected_availability_fraction):
                candidates_by_task[task.task_id].append(len(candidates)); candidates.append(candidate)

    if any(not candidates_by_task.get(task.task_id) for task in base.tasks):
        return _empty_plan(model, "infeasible", "a task has no feasible day/team/defer candidate")

    vi = _VariableIndex()
    z_idx: dict[int, int] = {}
    for i, candidate in enumerate(candidates):
        z_idx[i] = vi.add(lower=0, upper=1, integer=True, cost=float(candidate.total_cost))

    order_q: dict[tuple[int, int], int] = {}
    order_y: dict[tuple[int, int], int] = {}
    active_part_keys = {(row.part_id, row.location_id) for row in model.part_requirements}
    supplier_rows = [row for row in model.supplier_options if (row.part_id, row.location_id) in active_part_keys]
    daily_supplier_capacity: dict[str, int] = {}
    for supplier in supplier_rows:
        daily_supplier_capacity[supplier.supplier_id] = int(supplier.supplier_daily_capacity_units)
    for supplier_index, supplier in enumerate(supplier_rows):
        for order_day in range(max(0, horizon - int(supplier.lead_time_days))):
            arrival_day = order_day + int(supplier.lead_time_days)
            if arrival_day >= horizon:
                continue
            factor = (1.0 + float(base.annual_discount_rate)) ** (-(order_day / 365.0))
            q = vi.add(lower=0, upper=int(supplier.maximum_order_quantity), integer=True,
                       cost=float(supplier.unit_cost_toman) * factor)
            y = vi.add(lower=0, upper=1, integer=True,
                       cost=float(supplier.fixed_order_cost_toman) * factor)
            order_q[(supplier_index, order_day)] = q
            order_y[(supplier_index, order_day)] = y

    inventory_idx: dict[tuple[str, str, int], int] = {}
    for inventory in model.inventories:
        for day in range(horizon):
            factor = (1.0 + float(base.annual_discount_rate)) ** (-((day + 1) / 365.0))
            inventory_idx[(inventory.part_id, inventory.location_id, day)] = vi.add(
                lower=int(inventory.safety_stock_units), upper=np.inf, integer=True,
                cost=float(inventory.holding_cost_per_unit_day_toman) * factor,
            )

    rows: list[int] = []
    cols: list[int] = []
    data: list[float] = []
    lower: list[float] = []
    upper: list[float] = []
    row_index = 0

    # Exactly one maintenance assignment/defer decision per task.
    for task in base.tasks:
        for candidate_idx in candidates_by_task[task.task_id]:
            rows.append(row_index); cols.append(z_idx[candidate_idx]); data.append(1.0)
        lower.append(1.0); upper.append(1.0); row_index += 1

    # Shared skill-hour capacity by team/day.
    for team in base.teams:
        for day in range(horizon):
            matching = [i for i, c in enumerate(candidates) if c.team is not None and c.team.team_id == team.team_id and c.day == day]
            for i in matching:
                rows.append(row_index); cols.append(z_idx[i]); data.append(float(candidates[i].task.duration_hours))
            if matching:
                lower.append(-np.inf); upper.append(float(team.daily_capacity_hours[day])); row_index += 1

    # Supplier purchase quantity is activated by one binary order decision.
    for key, q_idx in order_q.items():
        supplier_index, order_day = key
        supplier = supplier_rows[supplier_index]
        y_idx = order_y[key]
        rows.extend([row_index, row_index]); cols.extend([q_idx, y_idx])
        data.extend([1.0, -float(supplier.maximum_order_quantity)])
        lower.append(-np.inf); upper.append(0.0); row_index += 1
        rows.extend([row_index, row_index]); cols.extend([q_idx, y_idx])
        data.extend([1.0, -float(supplier.minimum_order_quantity)])
        lower.append(0.0); upper.append(np.inf); row_index += 1

    # Shared supplier daily capacity across all part/location options.
    supplier_ids = sorted(daily_supplier_capacity)
    for supplier_id in supplier_ids:
        for order_day in range(horizon):
            matching = [q_idx for (s_idx, d), q_idx in order_q.items()
                        if d == order_day and supplier_rows[s_idx].supplier_id == supplier_id]
            if matching:
                for q_idx in matching:
                    rows.append(row_index); cols.append(q_idx); data.append(1.0)
                lower.append(-np.inf); upper.append(float(daily_supplier_capacity[supplier_id])); row_index += 1

    # Inventory flow: closing = prior closing + receipts - consumed parts.
    supplier_index_by_key: dict[tuple[str, str], list[int]] = defaultdict(list)
    for supplier_index, supplier in enumerate(supplier_rows):
        supplier_index_by_key[(supplier.part_id, supplier.location_id)].append(supplier_index)
    requirement_by_task_part: dict[tuple[str, str, str], int] = {
        (req.task_id, req.part_id, req.location_id): int(req.quantity_units) for req in model.part_requirements
    }
    for inventory in model.inventories:
        part_key = (inventory.part_id, inventory.location_id)
        for day in range(horizon):
            closing_idx = inventory_idx[(inventory.part_id, inventory.location_id, day)]
            rows.append(row_index); cols.append(closing_idx); data.append(1.0)
            if day > 0:
                prev_idx = inventory_idx[(inventory.part_id, inventory.location_id, day - 1)]
                rows.append(row_index); cols.append(prev_idx); data.append(-1.0)
            # Receipts arriving at the start of this day.
            for supplier_index in supplier_index_by_key.get(part_key, []):
                supplier = supplier_rows[supplier_index]
                order_day = day - int(supplier.lead_time_days)
                q_idx = order_q.get((supplier_index, order_day))
                if q_idx is not None:
                    rows.append(row_index); cols.append(q_idx); data.append(-1.0)
            # Maintenance consumption at the selected task service day.
            for task_id, task_requirements in req_by_task.items():
                qty = requirement_by_task_part.get((task_id, inventory.part_id, inventory.location_id))
                if qty is None:
                    continue
                for candidate_idx in candidates_by_task[task_id]:
                    candidate = candidates[candidate_idx]
                    if candidate.day == day:
                        rows.append(row_index); cols.append(z_idx[candidate_idx]); data.append(float(qty))
            lower.append(float(inventory.initial_on_hand_units) if day == 0 else 0.0)
            upper.append(float(inventory.initial_on_hand_units) if day == 0 else 0.0)
            row_index += 1

    matrix = coo_matrix((data, (rows, cols)), shape=(row_index, len(vi.lower))).tocsc()
    result = milp(
        c=np.asarray(vi.cost, dtype=float),
        integrality=np.asarray(vi.integrality, dtype=int),
        bounds=Bounds(np.asarray(vi.lower, dtype=float), np.asarray(vi.upper, dtype=float)),
        constraints=LinearConstraint(matrix, np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)),
        options={"time_limit": float(base.time_limit_seconds), "mip_rel_gap": 0.0},
    )
    if result.x is None:
        if result.status == 2:
            return _empty_plan(model, "infeasible", str(result.message))
        return _empty_plan(model, "solver_error", str(result.message))

    chosen_candidate_indices = [i for i in range(len(candidates)) if result.x[z_idx[i]] > 0.5]
    chosen_by_task = {candidates[i].task.task_id: candidates[i] for i in chosen_candidate_indices}
    status: Literal["optimal", "time_limit", "solver_error"] = (
        "optimal" if result.status == 0 else ("time_limit" if result.status == 1 else "solver_error")
    )
    _assign_team_times(chosen_by_task)

    task_cost = sum(candidate.total_cost for candidate in chosen_by_task.values())
    maintenance_plan = _build_preventive_plan(
        model, candidates, candidates_by_task, chosen_candidate_indices,
        status=status, objective=task_cost, mip_gap=getattr(result, "mip_gap", None),
    )

    purchase_orders: list[SparePurchaseOrderDecision] = []
    procurement_pv = 0.0
    for (supplier_index, order_day), q_idx in sorted(order_q.items()):
        quantity = int(round(float(result.x[q_idx])))
        if quantity <= 0:
            continue
        supplier = supplier_rows[supplier_index]
        y_value = float(result.x[order_y[(supplier_index, order_day)]])
        fixed_cost = float(supplier.fixed_order_cost_toman) if y_value > 0.5 else 0.0
        total = quantity * float(supplier.unit_cost_toman) + fixed_cost
        factor = (1.0 + float(base.annual_discount_rate)) ** (-(order_day / 365.0))
        procurement_pv += total * factor
        purchase_orders.append(SparePurchaseOrderDecision(
            supplier_id=supplier.supplier_id, part_id=supplier.part_id, location_id=supplier.location_id,
            order_day_index=order_day, arrival_day_index=order_day + int(supplier.lead_time_days),
            quantity_units=quantity, unit_cost_toman=supplier.unit_cost_toman,
            fixed_order_cost_toman=fixed_cost, total_order_cost_toman=total,
            source_note=supplier.source_note,
        ))

    projections: list[SpareInventoryProjection] = []
    holding_pv = 0.0
    ending: dict[str, int] = {}
    for inventory in model.inventories:
        closing_prev = int(inventory.initial_on_hand_units)
        for day in range(horizon):
            receipts = sum(
                int(round(float(result.x[q_idx])))
                for (supplier_index, order_day), q_idx in order_q.items()
                if supplier_rows[supplier_index].part_id == inventory.part_id
                and supplier_rows[supplier_index].location_id == inventory.location_id
                and order_day + int(supplier_rows[supplier_index].lead_time_days) == day
            )
            consumption = 0
            for candidate_idx in chosen_candidate_indices:
                candidate = candidates[candidate_idx]
                if candidate.day != day:
                    continue
                consumption += requirement_by_task_part.get(
                    (candidate.task.task_id, inventory.part_id, inventory.location_id), 0
                )
            closing = int(round(float(result.x[inventory_idx[(inventory.part_id, inventory.location_id, day)]])))
            projections.append(SpareInventoryProjection(
                part_id=inventory.part_id, location_id=inventory.location_id, day_index=day,
                opening_units=closing_prev, receipts_units=receipts,
                maintenance_consumption_units=consumption, closing_units=closing,
                safety_stock_units=inventory.safety_stock_units,
            ))
            factor = (1.0 + float(base.annual_discount_rate)) ** (-((day + 1) / 365.0))
            holding_pv += closing * float(inventory.holding_cost_per_unit_day_toman) * factor
            closing_prev = closing
        ending[f"{inventory.location_id}::{inventory.part_id}"] = closing_prev

    total_objective = float(result.fun)
    input_payload = model.model_dump(mode="json")
    return SpareAwareMaintenancePlan(
        scenario_id=base.scenario_id, horizon_days=horizon, termination_status=status,
        objective_total_system_cost_npv_toman=max(0.0, total_objective),
        maintenance_cost_npv_toman=max(0.0, task_cost),
        procurement_purchase_cost_npv_toman=max(0.0, procurement_pv),
        inventory_holding_cost_npv_toman=max(0.0, holding_pv),
        maintenance_plan=maintenance_plan, purchase_orders=purchase_orders,
        inventory_projection=projections, ending_inventory_units=ending,
        mip_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None,
        solver_message=str(result.message), data_provenance=model.data_provenance,
        data_provenance_note=model.data_provenance_note,
        input_hash=stable_payload_hash(input_payload), limitations=_LIMITATIONS_SPARES,
        run_metadata=build_run_metadata(
            "joint_preventive_maintenance_and_spare_parts_milp",
            ("optimal over generated task-day-team assignments and deterministic supplier order-day variables"
             if status == "optimal" else "feasible incumbent; optimality not proven"),
            assumptions=[
                "supplier receipts arrive at the start of their declared arrival day",
                "maintenance consumes all declared task parts on the selected service day",
                "daily supplier capacity is shared across that supplier's part/location options",
                "end-of-day inventory must remain at or above safety stock",
                "maintenance costs reuse the 0.21 candidate evaluation; procurement and holding costs are discounted by order/day timing",
            ], limitations=_LIMITATIONS_SPARES, input_payload=input_payload,
            config_payload={"solver": "scipy.optimize.milp", "time_limit_seconds": float(base.time_limit_seconds)},
            solver_name="scipy.optimize.milp", termination_status=status,
            solver_gap=(float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None),
            time_limit_seconds=float(base.time_limit_seconds), model_version="0.22.0",
            input_contract_version="0.22.0",
        ),
    )


def _assign_team_times(chosen_by_task: dict[str, _Candidate]) -> None:
    next_team_time: dict[tuple[str, int], float] = {}
    for task_id, candidate in sorted(
        chosen_by_task.items(),
        key=lambda item: (item[1].team.team_id if item[1].team else "", item[1].day if item[1].day is not None else -1, item[0]),
    ):
        if candidate.action == "defer" or candidate.team is None or candidate.day is None:
            continue
        key = (candidate.team.team_id, candidate.day)
        cursor = next_team_time.get(key, candidate.day * 24.0 + float(candidate.team.shift_start_hour))
        candidate.start_time = cursor
        candidate.end_time = cursor + float(candidate.task.duration_hours)
        next_team_time[key] = candidate.end_time


def _build_preventive_plan(model, candidates, candidates_by_task, selected_indices, *, status, objective, mip_gap):
    selected_set = set(selected_indices)
    selected_by_task = {candidates[idx].task.task_id: candidates[idx] for idx in selected_indices}
    decisions = []
    evaluations = []
    total_failures = 0.0
    total_downtime = 0.0
    for task in model.maintenance_scenario.tasks:
        chosen = selected_by_task[task.task_id]
        baseline_task = task.model_copy(update={"deferral_penalty_toman": 0.0})
        baseline = _Candidate(
            task_index=model.maintenance_scenario.tasks.index(task), task=baseline_task,
            team=None, day=None, horizon_days=int(model.maintenance_scenario.horizon_days),
            annual_discount_rate=float(model.maintenance_scenario.annual_discount_rate),
        )
        if chosen.action == "schedule":
            total_downtime += float(task.duration_hours)
        total_failures += chosen.expected_failures
        decisions.append(PreventiveMaintenanceTaskDecision(
            task_id=task.task_id, asset_id=task.asset_id,
            status="deferred" if chosen.action == "defer" else "scheduled",
            selected_team_id=chosen.team.team_id if chosen.team else None,
            selected_day_index=chosen.day, start_time_hours=chosen.start_time, end_time_hours=chosen.end_time,
            expected_failures=chosen.expected_failures,
            expected_availability_fraction=chosen.availability,
            expected_cost_npv_toman=chosen.total_cost,
            direct_maintenance_cost_toman=(float(task.maintenance_cost_toman) if chosen.action == "schedule" else 0.0),
            post_maintenance_failure_rate_multiplier=(
                float(task.post_maintenance_failure_rate_multiplier) if chosen.action == "schedule" else None
            ),
            baseline_no_maintenance_cost_npv_toman=baseline.total_cost,
            expected_cost_savings_vs_no_maintenance_toman=baseline.total_cost - chosen.total_cost,
            selected_action_kind=task.action_kind if chosen.action == "schedule" else None,
            cost_bearer=task.cost_bearer if chosen.action == "schedule" else None,
            source_note=task.source_note,
        ))
        for idx in candidates_by_task[task.task_id]:
            evaluations.append(candidates[idx].record(selected=(idx in selected_set)))
    return PreventiveMaintenancePlan(
        scenario_id=model.maintenance_scenario.scenario_id, horizon_days=model.maintenance_scenario.horizon_days,
        termination_status=status, objective_total_expected_cost_npv_toman=max(0.0, float(objective)),
        mip_gap=float(mip_gap) if mip_gap is not None else None,
        planned_task_count=sum(item.status == "scheduled" for item in decisions),
        deferred_task_count=sum(item.status == "deferred" for item in decisions),
        total_expected_failures=total_failures, total_scheduled_downtime_hours=total_downtime,
        decisions=decisions, candidate_evaluations=evaluations, limitations=_LIMITATIONS + _LIMITATIONS_SPARES,
        data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
        input_hash=stable_payload_hash(model.model_dump(mode="json")),
        run_metadata=build_run_metadata(
            "preventive_maintenance_team_capacity_milp_with_parts_constraints",
            "maintenance assignment component of the joint spare-aware optimization",
            assumptions=["maintenance candidate costs reuse the MEPO 0.21 expected-failure approximation"],
            limitations=_LIMITATIONS_SPARES, input_payload=model.model_dump(mode="json"),
            solver_name="scipy.optimize.milp", termination_status=status,
            config_payload={"joint_maintenance_parts_milp": True, "horizon_days": int(model.maintenance_scenario.horizon_days)},
            solver_gap=(float(mip_gap) if mip_gap is not None else None),
            time_limit_seconds=float(model.maintenance_scenario.time_limit_seconds), model_version="0.22.0",
        ),
    )


def _empty_plan(model, status, message):
    return SpareAwareMaintenancePlan(
        scenario_id=model.maintenance_scenario.scenario_id,
        horizon_days=model.maintenance_scenario.horizon_days,
        termination_status=status, objective_total_system_cost_npv_toman=None,
        maintenance_cost_npv_toman=None, procurement_purchase_cost_npv_toman=None,
        inventory_holding_cost_npv_toman=None, maintenance_plan=None,
        purchase_orders=[], inventory_projection=[], ending_inventory_units={}, mip_gap=None,
        solver_message=message, data_provenance=model.data_provenance,
        data_provenance_note=model.data_provenance_note,
        input_hash=stable_payload_hash(model.model_dump(mode="json")),
        limitations=_LIMITATIONS_SPARES,
        run_metadata={"termination_status": status, "message": message},
    )


_LIMITATIONS_SPARES = _LIMITATIONS + [
    "Condition degradation indices must be normalized externally; raw heterogeneous sensor channels are not calibrated here.",
    "Condition hazard multipliers are analyst-specified calibration assumptions, not learned causal effects.",
    "Spare-part demand is deterministic and tied to scheduled maintenance tasks; stochastic corrective-failure part demand is not modeled.",
    "Supplier lead time is deterministic in whole days; supplier reliability, partial deliveries, transport capacity and price uncertainty are excluded.",
    "Receipts are available at the start of arrival day; intra-day ordering and receiving cutoffs are not represented.",
    "Inventory is constrained per part and location; transfer/rebalancing of spare parts between locations is not modeled.",
    "The objective minimizes total resource-system cost, not platform profit alone; payer attribution is not modeled for procurement/holding expense.",
    "Technician travel, crew routing, sequence-dependent setup and repair queueing are not modeled.",
]
