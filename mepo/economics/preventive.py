"""Preventive-maintenance scheduling with pooled technician-hour capacity.

The optimizer chooses one day/team for each mandatory task, or may defer an
optional task. Expected corrective-failure costs are evaluated under a
constant-rate Poisson model before and after the planned service. This is a
transparent planning approximation, not condition-based prognostics.
"""
from __future__ import annotations

from collections import defaultdict
from math import isfinite
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from mepo.schemas import NonNegativeFinite, PositiveFinite, UnitInterval, build_run_metadata, stable_payload_hash


class MaintenanceTeamCapacity(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    team_id: str = Field(min_length=1)
    skills: list[str] = Field(min_length=1)
    daily_capacity_hours: list[NonNegativeFinite] = Field(min_length=1)
    shift_start_hour: NonNegativeFinite = Field(ge=0, lt=24)

    @model_validator(mode="after")
    def validate_team(self):
        if not self.team_id.strip() or any(not item.strip() for item in self.skills):
            raise ValueError("team_id and skills must be non-blank")
        if len(self.skills) != len(set(self.skills)):
            raise ValueError("team skills must be unique")
        if any(float(self.shift_start_hour) + float(value) > 24.0 + 1e-9 for value in self.daily_capacity_hours):
            raise ValueError("daily team capacity must fit within the declared same-day shift")
        return self


class PreventiveMaintenanceTask(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    task_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    required_skill: str = Field(min_length=1)
    earliest_day_index: StrictInt = Field(ge=0)
    latest_day_index: StrictInt = Field(ge=0)
    duration_hours: PositiveFinite
    maintenance_cost_toman: NonNegativeFinite
    downtime_opportunity_cost_per_hour_toman: NonNegativeFinite
    failure_rate_per_1000_operating_hours: NonNegativeFinite
    post_maintenance_failure_rate_multiplier: UnitInterval
    operating_hours_per_day: PositiveFinite = Field(le=24)
    expected_corrective_repair_cost_per_failure_toman: NonNegativeFinite
    expected_corrective_repair_downtime_hours: NonNegativeFinite
    mandatory: bool = True
    deferral_penalty_toman: NonNegativeFinite = 0.0
    minimum_expected_availability_fraction: UnitInterval | None = None
    cost_bearer: Literal["platform", "owner"] = "platform"
    action_kind: Literal["preventive_maintenance", "inspection", "calibration"] = "preventive_maintenance"
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_task(self):
        if not all(value.strip() for value in (self.task_id, self.asset_id, self.equipment_category, self.required_skill, self.source_note)):
            raise ValueError("task identifiers, category, skill and source_note must be non-blank")
        if self.latest_day_index < self.earliest_day_index:
            raise ValueError("latest_day_index must be >= earliest_day_index")
        if self.cost_bearer == "owner" and not self.asset_id:
            raise ValueError("owner-borne maintenance requires an asset identifier")
        return self


class PreventiveMaintenanceScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    scenario_id: str = Field(min_length=1)
    horizon_days: StrictInt = Field(gt=0, le=3650)
    annual_discount_rate: UnitInterval = 0.0
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str = Field(min_length=1)
    tasks: list[PreventiveMaintenanceTask] = Field(min_length=1)
    teams: list[MaintenanceTeamCapacity] = Field(min_length=1)
    time_limit_seconds: PositiveFinite = 30.0

    @model_validator(mode="after")
    def validate_scenario(self):
        if not self.scenario_id.strip() or not self.data_provenance_note.strip():
            raise ValueError("scenario_id and data_provenance_note must be non-blank")
        task_ids = [item.task_id for item in self.tasks]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("task_id values must be unique")
        asset_ids = [item.asset_id for item in self.tasks]
        if len(asset_ids) != len(set(asset_ids)):
            raise ValueError("one preventive-maintenance task per physical asset is supported per planning horizon")
        team_ids = [item.team_id for item in self.teams]
        if len(team_ids) != len(set(team_ids)):
            raise ValueError("team_id values must be unique")
        all_skills = {skill for team in self.teams for skill in team.skills}
        for task in self.tasks:
            if task.latest_day_index >= self.horizon_days:
                raise ValueError(f"task {task.task_id!r} latest_day_index falls outside the planning horizon")
            if task.earliest_day_index >= self.horizon_days:
                raise ValueError(f"task {task.task_id!r} earliest_day_index falls outside the planning horizon")
            if task.required_skill not in all_skills:
                raise ValueError(f"no maintenance team provides required skill {task.required_skill!r}")
            if task.duration_hours > 24:
                raise ValueError("maintenance task duration cannot exceed 24 hours")
        for team in self.teams:
            if len(team.daily_capacity_hours) != self.horizon_days:
                raise ValueError(f"team {team.team_id!r} daily_capacity_hours must match horizon_days")
        return self


class PreventiveMaintenanceCandidateEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    task_id: str
    asset_id: str
    team_id: str | None
    day_index: StrictInt | None
    action: Literal["schedule", "defer"]
    start_time_hours: NonNegativeFinite | None
    end_time_hours: NonNegativeFinite | None
    expected_failures: NonNegativeFinite
    expected_corrective_failure_cost_pv_toman: NonNegativeFinite
    scheduled_maintenance_cost_pv_toman: NonNegativeFinite
    scheduled_downtime_cost_pv_toman: NonNegativeFinite
    total_expected_cost_npv_toman: NonNegativeFinite
    expected_availability_fraction: UnitInterval
    selected: bool = False
    explanation: str


class PreventiveMaintenanceTaskDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    task_id: str
    asset_id: str
    status: Literal["scheduled", "deferred"]
    selected_team_id: str | None
    selected_day_index: StrictInt | None
    start_time_hours: float | None
    end_time_hours: float | None
    expected_failures: NonNegativeFinite
    expected_availability_fraction: UnitInterval
    expected_cost_npv_toman: NonNegativeFinite
    direct_maintenance_cost_toman: NonNegativeFinite
    post_maintenance_failure_rate_multiplier: UnitInterval | None
    baseline_no_maintenance_cost_npv_toman: NonNegativeFinite
    expected_cost_savings_vs_no_maintenance_toman: float
    selected_action_kind: Literal["preventive_maintenance", "inspection", "calibration"] | None
    cost_bearer: Literal["platform", "owner"] | None
    source_note: str


class PreventiveMaintenancePlan(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    model_name: str = "preventive_maintenance_team_capacity_milp"
    model_version: str = "0.21.0"
    scenario_id: str
    horizon_days: StrictInt
    termination_status: Literal["optimal", "time_limit", "infeasible", "solver_error"]
    objective_total_expected_cost_npv_toman: NonNegativeFinite | None
    mip_gap: float | None
    planned_task_count: StrictInt = Field(ge=0)
    deferred_task_count: StrictInt = Field(ge=0)
    total_expected_failures: NonNegativeFinite
    total_scheduled_downtime_hours: NonNegativeFinite
    decisions: list[PreventiveMaintenanceTaskDecision]
    candidate_evaluations: list[PreventiveMaintenanceCandidateEvaluation]
    limitations: list[str]
    data_provenance: Literal["observed", "synthetic", "mixed"]
    data_provenance_note: str
    input_hash: str
    run_metadata: dict


class _Candidate:
    def __init__(self, *, task_index: int, task: PreventiveMaintenanceTask, team: MaintenanceTeamCapacity | None,
                 day: int | None, horizon_days: int, annual_discount_rate: float):
        self.task_index = task_index
        self.task = task
        self.team = team
        self.day = day
        self.action = "defer" if day is None else "schedule"
        self.start_time = None if day is None or team is None else day * 24.0 + float(team.shift_start_hour)
        self.end_time = None if self.start_time is None else self.start_time + float(task.duration_hours)
        self.expected_failures = 0.0
        self.failure_cost_pv = 0.0
        self.maintenance_cost_pv = 0.0
        self.downtime_cost_pv = 0.0
        self.availability = 1.0
        self.total_cost = 0.0
        self._evaluate(horizon_days, annual_discount_rate)

    def _evaluate(self, horizon_days: int, annual_discount_rate: float) -> None:
        t = self.task
        daily_hours = float(t.operating_hours_per_day)
        rate = float(t.failure_rate_per_1000_operating_hours) / 1000.0
        failure_loss = (
            float(t.expected_corrective_repair_cost_per_failure_toman)
            + float(t.expected_corrective_repair_downtime_hours) * float(t.downtime_opportunity_cost_per_hour_toman)
        )
        total_expected_downtime = 0.0
        if self.action == "defer":
            rate_multiplier_schedule = [1.0] * horizon_days
            direct_cost = 0.0
            scheduled_downtime_cost = 0.0
        else:
            assert self.day is not None
            rate_multiplier_schedule = [
                1.0 if day < self.day else (float(t.post_maintenance_failure_rate_multiplier) if day > self.day else 0.0)
                for day in range(horizon_days)
            ]
            discount_at_action = (1.0 + annual_discount_rate) ** (-(self.day / 365.0))
            direct_cost = float(t.maintenance_cost_toman) * discount_at_action
            scheduled_downtime_cost = (
                float(t.duration_hours) * float(t.downtime_opportunity_cost_per_hour_toman) * discount_at_action
            )
            total_expected_downtime += float(t.duration_hours)
        for day, multiplier in enumerate(rate_multiplier_schedule):
            expected_failures_day = rate * daily_hours * multiplier
            self.expected_failures += expected_failures_day
            discount = (1.0 + annual_discount_rate) ** (-((day + 0.5) / 365.0))
            self.failure_cost_pv += expected_failures_day * failure_loss * discount
            total_expected_downtime += expected_failures_day * float(t.expected_corrective_repair_downtime_hours)
        total_required_hours = daily_hours * horizon_days
        self.availability = max(0.0, min(1.0, 1.0 - total_expected_downtime / total_required_hours))
        if self.action == "defer":
            direct_cost += float(t.deferral_penalty_toman)
        self.maintenance_cost_pv = direct_cost
        self.downtime_cost_pv = scheduled_downtime_cost
        self.total_cost = self.failure_cost_pv + direct_cost + scheduled_downtime_cost
        if not isfinite(self.total_cost):
            raise ValueError(f"candidate for task {t.task_id!r} produced a non-finite cost")

    def record(self, selected: bool = False) -> PreventiveMaintenanceCandidateEvaluation:
        return PreventiveMaintenanceCandidateEvaluation(
            task_id=self.task.task_id, asset_id=self.task.asset_id,
            team_id=self.team.team_id if self.team else None,
            day_index=self.day, action=self.action,
            start_time_hours=self.start_time, end_time_hours=self.end_time,
            expected_failures=self.expected_failures,
            expected_corrective_failure_cost_pv_toman=self.failure_cost_pv,
            scheduled_maintenance_cost_pv_toman=self.maintenance_cost_pv,
            scheduled_downtime_cost_pv_toman=self.downtime_cost_pv,
            total_expected_cost_npv_toman=self.total_cost,
            expected_availability_fraction=self.availability,
            selected=selected,
            explanation=("optional task deferred" if self.action == "defer" else
                         "day-level approximation: no operating exposure is counted on the scheduled service day"),
        )


def solve_preventive_maintenance_schedule(scenario: PreventiveMaintenanceScenario | dict) -> PreventiveMaintenancePlan:
    """Schedule maintenance tasks over days and skill pools using a binary MILP."""
    model = scenario if isinstance(scenario, PreventiveMaintenanceScenario) else PreventiveMaintenanceScenario.model_validate(scenario)
    team_by_id = {team.team_id: team for team in model.teams}
    candidates: list[_Candidate] = []
    candidates_by_task: dict[str, list[int]] = defaultdict(list)
    for task_index, task in enumerate(model.tasks):
        for day in range(int(task.earliest_day_index), int(task.latest_day_index) + 1):
            for team in model.teams:
                if task.required_skill not in team.skills:
                    continue
                if float(task.duration_hours) > float(team.daily_capacity_hours[day]) + 1e-9:
                    continue
                if float(team.shift_start_hour) + float(task.duration_hours) > 24.0 + 1e-9:
                    continue
                candidate = _Candidate(
                    task_index=task_index, task=task, team=team, day=day,
                    horizon_days=int(model.horizon_days), annual_discount_rate=float(model.annual_discount_rate),
                )
                if task.minimum_expected_availability_fraction is not None and candidate.availability + 1e-9 < float(task.minimum_expected_availability_fraction):
                    continue
                candidates_by_task[task.task_id].append(len(candidates))
                candidates.append(candidate)
        if not task.mandatory:
            candidate = _Candidate(
                task_index=task_index, task=task, team=None, day=None,
                horizon_days=int(model.horizon_days), annual_discount_rate=float(model.annual_discount_rate),
            )
            if task.minimum_expected_availability_fraction is None or candidate.availability + 1e-9 >= float(task.minimum_expected_availability_fraction):
                candidates_by_task[task.task_id].append(len(candidates))
                candidates.append(candidate)

    if any(not candidates_by_task.get(task.task_id) for task in model.tasks):
        return _infeasible_plan(model, candidates)

    # Variables are candidate assignments. Each task selects exactly one
    # candidate; optional tasks have a defer candidate. Daily team hours are
    # shared across all categories and assets assigned to that team.
    n = len(candidates)
    rows: list[int] = []
    cols: list[int] = []
    data: list[float] = []
    lower: list[float] = []
    upper: list[float] = []
    row_index = 0
    for task in model.tasks:
        for col in candidates_by_task[task.task_id]:
            rows.append(row_index); cols.append(col); data.append(1.0)
        lower.append(1.0); upper.append(1.0); row_index += 1
    for team in model.teams:
        for day in range(int(model.horizon_days)):
            capacity = float(team.daily_capacity_hours[day])
            matching = [
                idx for idx, item in enumerate(candidates)
                if item.team is not None and item.team.team_id == team.team_id and item.day == day
            ]
            if matching:
                for col in matching:
                    rows.append(row_index); cols.append(col); data.append(float(candidates[col].task.duration_hours))
                lower.append(-np.inf); upper.append(capacity); row_index += 1
    matrix = coo_matrix((data, (rows, cols)), shape=(row_index, n)).tocsc()
    costs = np.asarray([item.total_cost for item in candidates], dtype=float)
    result = milp(
        c=costs,
        integrality=np.ones(n, dtype=int),
        bounds=Bounds(np.zeros(n), np.ones(n)),
        constraints=LinearConstraint(matrix, np.asarray(lower), np.asarray(upper)),
        options={"time_limit": float(model.time_limit_seconds), "mip_rel_gap": 0.0},
    )
    if result.x is None:
        if result.status == 2:
            return _infeasible_plan(model, candidates)
        return _solver_error_plan(model, candidates, str(result.message))
    selected_indices = [idx for idx, value in enumerate(result.x) if value > 0.5]
    selected_set = set(selected_indices)
    selected_by_task = {candidates[idx].task.task_id: candidates[idx] for idx in selected_indices}

    # Assign sequential within-day start times per team. This creates a
    # conflict-free crew schedule from the pooled daily-hour decisions.
    next_team_time: dict[tuple[str, int], float] = {}
    for task_id, candidate in sorted(
        selected_by_task.items(),
        key=lambda item: (item[1].team.team_id if item[1].team else "", item[1].day if item[1].day is not None else -1, item[0]),
    ):
        if candidate.action == "defer" or candidate.team is None or candidate.day is None:
            continue
        key = (candidate.team.team_id, candidate.day)
        cursor = next_team_time.get(key, candidate.day * 24.0 + float(candidate.team.shift_start_hour))
        candidate.start_time = cursor
        candidate.end_time = cursor + float(candidate.task.duration_hours)
        next_team_time[key] = candidate.end_time

    decisions: list[PreventiveMaintenanceTaskDecision] = []
    evaluations: list[PreventiveMaintenanceCandidateEvaluation] = []
    total_failures = 0.0
    total_downtime = 0.0
    for task in model.tasks:
        chosen = selected_by_task[task.task_id]
        baseline_task = task.model_copy(update={"deferral_penalty_toman": 0.0})
        baseline = _Candidate(
            task_index=model.tasks.index(task), task=baseline_task, team=None, day=None,
            horizon_days=int(model.horizon_days), annual_discount_rate=float(model.annual_discount_rate),
        )
        if chosen.action == "schedule":
            total_downtime += float(task.duration_hours)
        total_failures += chosen.expected_failures
        decisions.append(PreventiveMaintenanceTaskDecision(
            task_id=task.task_id, asset_id=task.asset_id,
            status="deferred" if chosen.action == "defer" else "scheduled",
            selected_team_id=chosen.team.team_id if chosen.team else None,
            selected_day_index=chosen.day,
            start_time_hours=chosen.start_time, end_time_hours=chosen.end_time,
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

    objective = float(result.fun)
    return PreventiveMaintenancePlan(
        scenario_id=model.scenario_id, horizon_days=model.horizon_days,
        termination_status="optimal" if result.status == 0 else "time_limit",
        objective_total_expected_cost_npv_toman=max(0.0, objective),
        mip_gap=float(getattr(result, "mip_gap", 0.0)) if getattr(result, "mip_gap", None) is not None else None,
        planned_task_count=sum(item.status == "scheduled" for item in decisions),
        deferred_task_count=sum(item.status == "deferred" for item in decisions),
        total_expected_failures=total_failures,
        total_scheduled_downtime_hours=total_downtime,
        decisions=decisions, candidate_evaluations=evaluations,
        limitations=_LIMITATIONS,
        data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
        input_hash=stable_payload_hash(model.model_dump(mode="json")),
        run_metadata=build_run_metadata(
            "preventive_maintenance_team_capacity_milp",
            (
                "optimal over the generated task-day-team assignment candidates and daily skill-hour capacities"
                if result.status == 0 else
                "feasible incumbent over the generated task-day-team assignment candidates; optimality not proven"
            ),
            assumptions=["One task per asset per horizon", "Day-level expected-failure exposure approximation"],
            limitations=_LIMITATIONS,
            input_payload=model.model_dump(mode="json"),
            config_payload={"solver": "scipy.optimize.milp", "time_limit_seconds": float(model.time_limit_seconds)},
            solver_name="scipy.optimize.milp", termination_status=("optimal" if result.status == 0 else "time_limit"),
            solver_gap=(float(result.mip_gap) if getattr(result, "mip_gap", None) is not None else None),
            time_limit_seconds=float(model.time_limit_seconds), model_version="0.21.0",
            input_contract_version="0.21.0",
        ),
    )


_LIMITATIONS = [
    "Failure intensity is constant within each task's horizon and changes only by the explicit post-maintenance multiplier.",
    "The post-maintenance failure-rate multiplier is an analyst assumption; maintenance effectiveness is not causally estimated.",
    "One preventive task per physical asset per planning horizon is supported.",
    "The scheduled service day is assigned zero operating exposure in the day-level expected-failure approximation; this can understate failures if the asset could have operated before the service start.",
    "Technician capacity is pooled skill-hours per day; travel, parts inventory, crew routing, sequence-dependent setup and intra-day breaks are not modelled.",
    "The optimizer schedules against technician-hour capacity but does not forecast stochastic rental conflicts; the event simulator evaluates whether planned windows can be executed without interrupting an active rental.",
    "A scheduled maintenance window that finds an occupied or transferring asset is marked missed; no automatic rescheduling is performed.",
]


def _infeasible_plan(model: PreventiveMaintenanceScenario, candidates: list[_Candidate]) -> PreventiveMaintenancePlan:
    return PreventiveMaintenancePlan(
        scenario_id=model.scenario_id, horizon_days=model.horizon_days,
        termination_status="infeasible", objective_total_expected_cost_npv_toman=None,
        mip_gap=None, planned_task_count=0, deferred_task_count=0,
        total_expected_failures=0.0, total_scheduled_downtime_hours=0.0,
        decisions=[], candidate_evaluations=[item.record() for item in candidates],
        limitations=_LIMITATIONS, data_provenance=model.data_provenance,
        data_provenance_note=model.data_provenance_note,
        input_hash=stable_payload_hash(model.model_dump(mode="json")),
        run_metadata=build_run_metadata(
            "preventive_maintenance_team_capacity_milp",
            "infeasible over the generated task-day-team assignment candidates",
            assumptions=["One task per asset per horizon", "Day-level expected-failure exposure approximation"],
            limitations=_LIMITATIONS, input_payload=model.model_dump(mode="json"),
            config_payload={"solver": "scipy.optimize.milp", "time_limit_seconds": float(model.time_limit_seconds)},
            solver_name="scipy.optimize.milp", termination_status="infeasible",
            time_limit_seconds=float(model.time_limit_seconds), model_version="0.21.0", input_contract_version="0.21.0",
        ),
    )


def _solver_error_plan(model: PreventiveMaintenanceScenario, candidates: list[_Candidate], message: str) -> PreventiveMaintenancePlan:
    return PreventiveMaintenancePlan(
        scenario_id=model.scenario_id, horizon_days=model.horizon_days,
        termination_status="solver_error", objective_total_expected_cost_npv_toman=None,
        mip_gap=None, planned_task_count=0, deferred_task_count=0,
        total_expected_failures=0.0, total_scheduled_downtime_hours=0.0,
        decisions=[], candidate_evaluations=[item.record() for item in candidates],
        limitations=_LIMITATIONS + [f"Solver message: {message}"],
        data_provenance=model.data_provenance, data_provenance_note=model.data_provenance_note,
        input_hash=stable_payload_hash(model.model_dump(mode="json")),
        run_metadata=build_run_metadata(
            "preventive_maintenance_team_capacity_milp",
            "solver did not return an incumbent schedule",
            limitations=_LIMITATIONS + [message], input_payload=model.model_dump(mode="json"),
            config_payload={"solver": "scipy.optimize.milp", "time_limit_seconds": float(model.time_limit_seconds)},
            solver_name="scipy.optimize.milp", termination_status="solver_error",
            time_limit_seconds=float(model.time_limit_seconds), model_version="0.21.0", input_contract_version="0.21.0",
        ),
    )
