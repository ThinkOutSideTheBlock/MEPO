"""Adapters that apply preventive-maintenance optimizer schedules to simulation."""
from __future__ import annotations

from mepo.economics.preventive import PreventiveMaintenancePlan
from mepo.simulation.contracts import EventSimulationConfig, ScheduledPreventiveMaintenance


def build_scheduled_preventive_maintenance(
    plan: PreventiveMaintenancePlan | dict,
) -> list[ScheduledPreventiveMaintenance]:
    """Convert scheduled optimizer decisions into validated simulator windows.

    Deferred tasks are omitted. The simulator still checks whether each planned
    window can start when its time arrives; if the asset is rented or moving,
    the window is marked missed rather than interrupting the customer.
    """
    parsed = plan if isinstance(plan, PreventiveMaintenancePlan) else PreventiveMaintenancePlan.model_validate(plan)
    if parsed.termination_status != "optimal":
        raise ValueError("only an optimal preventive-maintenance plan can be applied to simulation")
    schedule: list[ScheduledPreventiveMaintenance] = []
    for decision in parsed.decisions:
        if decision.status != "scheduled":
            continue
        if (
            decision.selected_team_id is None
            or decision.start_time_hours is None
            or decision.end_time_hours is None
            or decision.selected_action_kind is None
            or decision.cost_bearer is None
        ):
            raise ValueError(f"scheduled decision {decision.task_id!r} is missing team/time/action/cost-bearer details")
        schedule.append(ScheduledPreventiveMaintenance(
            task_id=decision.task_id,
            asset_id=decision.asset_id,
            action_kind=decision.selected_action_kind,
            team_id=decision.selected_team_id,
            start_time_hours=decision.start_time_hours,
            end_time_hours=decision.end_time_hours,
            direct_cost_toman=float(decision.direct_maintenance_cost_toman),
            post_maintenance_failure_rate_multiplier=(
                float(decision.post_maintenance_failure_rate_multiplier)
                if decision.post_maintenance_failure_rate_multiplier is not None else 1.0
            ),
            cost_bearer=decision.cost_bearer,
            source_note=(
                f"Plan {parsed.scenario_id}; input hash={parsed.input_hash}; "
                f"planned by the preventive-maintenance optimizer. {decision.source_note}"
            ),
        ))
    return schedule


def apply_preventive_maintenance_plan(
    config: EventSimulationConfig | dict,
    plan: PreventiveMaintenancePlan | dict,
    *,
    include_direct_cost_in_simulation: bool = True,
    direct_cost_by_task_toman: dict[str, float] | None = None,
) -> EventSimulationConfig:
    """Attach planned downtime windows to a simulation config.

    By default direct maintenance cost is transferred to the simulator so the
    standalone simulation contribution reflects the cash service cost. The
    optimizer's NPV remains a separate report; do not add the two objective
    values together. The flag can be disabled for availability-only comparisons.
    """
    model = config if isinstance(config, EventSimulationConfig) else EventSimulationConfig.model_validate(config)
    schedule = build_scheduled_preventive_maintenance(plan)
    direct_cost_by_task_toman = direct_cost_by_task_toman or {}
    if include_direct_cost_in_simulation and direct_cost_by_task_toman:
        scheduled_ids = {row.task_id for row in schedule}
        override_ids = set(direct_cost_by_task_toman)
        missing = scheduled_ids - override_ids
        extra = override_ids - scheduled_ids
        if missing or extra:
            raise ValueError(
                "direct_cost_by_task_toman keys must exactly match scheduled task IDs; "
                f"missing={sorted(missing)}, extra={sorted(extra)}"
            )
        schedule = [row.model_copy(update={
            "direct_cost_toman": float(direct_cost_by_task_toman[row.task_id]),
        }) for row in schedule]
    elif not include_direct_cost_in_simulation:
        if direct_cost_by_task_toman:
            raise ValueError("direct_cost_by_task_toman is not accepted unless include_direct_cost_in_simulation=True")
        schedule = [row.model_copy(update={"direct_cost_toman": 0.0}) for row in schedule]
    elif direct_cost_by_task_toman:
        raise ValueError("direct_cost_by_task_toman is not accepted unless include_direct_cost_in_simulation=True")
    merged = list(model.scheduled_preventive_maintenance) + schedule
    payload = model.model_dump(mode="json")
    payload["scheduled_preventive_maintenance"] = [item.model_dump(mode="json") for item in merged]
    return EventSimulationConfig.model_validate(payload)
