"""Multi-zone, multi-period asset rebalancing MILP for MEPO 0.12.

The model plans aggregate unit movements between anonymized service zones.
It is not a vehicle-routing or live-dispatch model. Travel-time lanes are
converted to integer planning periods with conservative ceiling rounding.
"""
from __future__ import annotations

from math import ceil, isfinite
from typing import Any

import numpy as np
import scipy
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from mepo.schemas import NonNegativeFinite, PositiveFinite, build_run_metadata


class RebalancingContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class RebalancingLane(RebalancingContract):
    lane_id: str = Field(min_length=1)
    origin_zone_id: str = Field(min_length=1)
    destination_zone_id: str = Field(min_length=1)
    travel_time_hours: PositiveFinite
    cost_per_unit_toman: NonNegativeFinite
    max_units_per_period: StrictInt = Field(gt=0)

    @model_validator(mode="after")
    def validate_od(self):
        if self.origin_zone_id == self.destination_zone_id:
            raise ValueError("rebalancing lane origin and destination must differ")
        return self


class ZonePeriodDemand(RebalancingContract):
    zone_id: str = Field(min_length=1)
    period: StrictInt = Field(ge=1)
    demand_units: StrictInt = Field(ge=0)
    unmet_penalty_per_unit_toman: PositiveFinite


class GeographicRebalancingScenario(RebalancingContract):
    scenario_id: str = Field(min_length=1)
    equipment_category: str = Field(min_length=1)
    horizon_periods: StrictInt = Field(gt=0, le=3650)
    period_hours: PositiveFinite = 24.0
    initial_inventory_by_zone: dict[str, StrictInt]
    lanes: list[RebalancingLane]
    demand: list[ZonePeriodDemand]
    holding_cost_per_unit_period_toman: NonNegativeFinite = 0.0

    @model_validator(mode="after")
    def validate_scenario(self):
        if not self.initial_inventory_by_zone:
            raise ValueError("initial_inventory_by_zone must define at least one zone")
        if any(value < 0 for value in self.initial_inventory_by_zone.values()):
            raise ValueError("initial inventory cannot be negative")
        lane_ids = [lane.lane_id for lane in self.lanes]
        if len(lane_ids) != len(set(lane_ids)):
            raise ValueError("rebalancing lane IDs must be unique")
        demand_keys = [(row.zone_id, row.period) for row in self.demand]
        if len(demand_keys) != len(set(demand_keys)):
            raise ValueError("demand must contain at most one row per zone and period")
        zones = set(self.initial_inventory_by_zone)
        for lane in self.lanes:
            zones.update([lane.origin_zone_id, lane.destination_zone_id])
        for row in self.demand:
            zones.add(row.zone_id)
            if row.period > self.horizon_periods:
                raise ValueError("demand period exceeds horizon_periods")
        missing_inventory = sorted(zones - set(self.initial_inventory_by_zone))
        if missing_inventory:
            raise ValueError(f"initial inventory must explicitly define all zones; missing={missing_inventory}")
        expected = {(zone, period) for zone in zones for period in range(1, self.horizon_periods + 1)}
        missing_demand_cells = sorted(expected - set(demand_keys))
        if missing_demand_cells:
            raise ValueError(
                "demand must explicitly cover every zone-period, including confirmed zero-demand cells; "
                f"missing={missing_demand_cells[:10]}"
            )
        return self


class RebalancingTransferDecision(RebalancingContract):
    lane_id: str
    origin_zone_id: str
    destination_zone_id: str
    departure_period: StrictInt = Field(ge=1)
    arrival_period: StrictInt = Field(ge=2)
    travel_time_periods: StrictInt = Field(ge=1)
    units: StrictInt = Field(gt=0)
    total_transfer_cost_toman: NonNegativeFinite


class RebalancingDemandOutcome(RebalancingContract):
    zone_id: str
    period: StrictInt = Field(ge=1)
    demand_units: StrictInt = Field(ge=0)
    served_units: StrictInt = Field(ge=0)
    unmet_units: StrictInt = Field(ge=0)
    unmet_penalty_toman: NonNegativeFinite

    @model_validator(mode="after")
    def reconcile(self):
        if self.served_units + self.unmet_units != self.demand_units:
            raise ValueError("served_units + unmet_units must equal demand_units")
        return self


class RebalancingInventoryBalance(RebalancingContract):
    zone_id: str
    period: StrictInt = Field(ge=1)
    opening_inventory: StrictInt = Field(ge=0)
    inbound_units: StrictInt = Field(ge=0)
    served_demand_units: StrictInt = Field(ge=0)
    outbound_units: StrictInt = Field(ge=0)
    closing_inventory: StrictInt = Field(ge=0)

    @model_validator(mode="after")
    def reconcile(self):
        expected = self.opening_inventory + self.inbound_units - self.served_demand_units - self.outbound_units
        if expected != self.closing_inventory:
            raise ValueError("inventory balance does not reconcile")
        return self


class GeographicRebalancingPlan(RebalancingContract):
    status: str
    message: str
    objective_cost_toman: NonNegativeFinite | None
    total_transfer_cost_toman: NonNegativeFinite
    total_unmet_penalty_toman: NonNegativeFinite
    total_holding_cost_toman: NonNegativeFinite
    total_unmet_units: StrictInt = Field(ge=0)
    transfer_decisions: list[RebalancingTransferDecision]
    demand_outcomes: list[RebalancingDemandOutcome]
    inventory_balances: list[RebalancingInventoryBalance]
    units_in_transit_at_horizon: StrictInt = Field(ge=0)
    solver_gap: NonNegativeFinite | None
    run_metadata: dict[str, Any]

    @model_validator(mode="after")
    def validate_objective(self):
        if self.status in {"optimal", "feasible_limit"}:
            if self.objective_cost_toman is None:
                raise ValueError("feasible plan requires objective_cost_toman")
            expected = (
                self.total_transfer_cost_toman
                + self.total_unmet_penalty_toman
                + self.total_holding_cost_toman
            )
            if abs(float(self.objective_cost_toman) - expected) > 1e-5:
                raise ValueError("objective cost must equal transfer cost plus unmet penalty")
        else:
            if self.objective_cost_toman is not None:
                raise ValueError("infeasible/error plan cannot expose objective cost")
        return self


def _highs_version() -> str:
    try:
        from scipy.optimize import _highspy
        core = _highspy._core
        version = f"{core.HIGHS_VERSION_MAJOR}.{core.HIGHS_VERSION_MINOR}.{core.HIGHS_VERSION_PATCH}"
        return f"SciPy {scipy.__version__}; HiGHS {version}"
    except (ImportError, AttributeError):
        return f"SciPy {scipy.__version__}; bundled HiGHS version not exposed"


def solve_geographic_rebalancing(
    scenario: GeographicRebalancingScenario | dict[str, Any],
    *,
    time_limit_seconds: float = 30.0,
    mip_rel_gap: float = 0.0,
) -> GeographicRebalancingPlan:
    """Minimize weighted unmet demand plus zone-transfer and holding cost.

    Demand is served at the beginning of each period; transfers departing in
    period t arrive at the beginning of t + ceil(travel_hours / period_hours).
    An arriving unit can serve demand in its arrival period. Transfers in
    progress beyond the horizon are reported as in-transit and do not enter
    end-of-horizon inventory.
    """
    model = scenario if isinstance(scenario, GeographicRebalancingScenario) else GeographicRebalancingScenario.model_validate(scenario)
    time_limit = float(time_limit_seconds)
    mip_gap = float(mip_rel_gap)
    if not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("time_limit_seconds must be finite and positive")
    if not isfinite(mip_gap) or mip_gap < 0:
        raise ValueError("mip_rel_gap must be finite and non-negative")

    zones = sorted(model.initial_inventory_by_zone)
    lanes = sorted(model.lanes, key=lambda lane: lane.lane_id)
    periods = range(1, model.horizon_periods + 1)
    demand_map = {(row.zone_id, row.period): row for row in model.demand}
    travel_periods = {
        lane.lane_id: max(1, int(ceil(float(lane.travel_time_hours) / float(model.period_hours) - 1e-12)))
        for lane in lanes
    }
    lane_map = {lane.lane_id: lane for lane in lanes}

    x_keys = [(lane.lane_id, period) for lane in lanes for period in periods]
    u_keys = [(zone, period) for zone in zones for period in periods]
    inv_keys = [(zone, period) for zone in zones for period in range(1, model.horizon_periods + 1)]
    x_idx = {key: i for i, key in enumerate(x_keys)}
    offset_u = len(x_keys)
    u_idx = {key: offset_u + i for i, key in enumerate(u_keys)}
    offset_inv = offset_u + len(u_keys)
    inv_idx = {key: offset_inv + i for i, key in enumerate(inv_keys)}
    nvars = offset_inv + len(inv_keys)
    if nvars == 0:
        raise ValueError("rebalancing model has no decision variables")

    c = np.zeros(nvars, dtype=float)
    lb = np.zeros(nvars, dtype=float)
    ub = np.full(nvars, np.inf, dtype=float)
    integrality = np.ones(nvars, dtype=int)

    demand_ub: dict[tuple[str, int], int] = {}
    penalty: dict[tuple[str, int], float] = {}
    for key in u_keys:
        row = demand_map.get(key)
        demand_ub[key] = int(row.demand_units) if row is not None else 0
        penalty[key] = float(row.unmet_penalty_per_unit_toman) if row is not None else 0.0
        ub[u_idx[key]] = demand_ub[key]
        c[u_idx[key]] = penalty[key]
    max_total_units = sum(int(value) for value in model.initial_inventory_by_zone.values())
    for key in x_keys:
        lane = lane_map[key[0]]
        ub[x_idx[key]] = min(int(lane.max_units_per_period), max_total_units)
        c[x_idx[key]] = float(lane.cost_per_unit_toman)
    for zone, period in inv_keys:
        ub[inv_idx[(zone, period)]] = max_total_units
        c[inv_idx[(zone, period)]] = float(model.holding_cost_per_unit_period_toman)

    rows = len(zones) * model.horizon_periods
    matrix = lil_matrix((rows, nvars), dtype=float)
    rhs = np.zeros(rows, dtype=float)
    row_index = 0
    for zone in zones:
        for period in periods:
            matrix[row_index, inv_idx[(zone, period)]] = 1.0
            if period > 1:
                matrix[row_index, inv_idx[(zone, period - 1)]] = -1.0
            arrivals = 0
            for lane in lanes:
                key = (lane.lane_id, period)
                if lane.origin_zone_id == zone:
                    matrix[row_index, x_idx[key]] += 1.0
                if lane.destination_zone_id == zone:
                    departure_period = period - travel_periods[lane.lane_id]
                    if departure_period >= 1:
                        matrix[row_index, x_idx[(lane.lane_id, departure_period)]] -= 1.0
            demand_row = demand_map.get((zone, period))
            if demand_row is not None:
                matrix[row_index, u_idx[(zone, period)]] -= 1.0
                rhs[row_index] = -int(demand_row.demand_units)
            else:
                rhs[row_index] = 0.0
            if period == 1:
                rhs[row_index] += int(model.initial_inventory_by_zone[zone])
            row_index += 1

    constraints = LinearConstraint(matrix.tocsr(), rhs, rhs)
    result = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=constraints,
        options={"time_limit": time_limit, "mip_rel_gap": mip_gap},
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

    decisions: list[dict[str, Any]] = []
    outcomes: list[dict[str, Any]] = []
    balances: list[dict[str, Any]] = []
    total_transfer_cost = 0.0
    total_unmet_penalty = 0.0
    total_holding_cost = 0.0
    total_unmet = 0
    in_transit = 0
    objective = None
    if result.x is not None:
        values = np.rint(result.x).astype(int)
        departures = {(lane.lane_id, period): int(values[x_idx[(lane.lane_id, period)]]) for lane in lanes for period in periods}
        unmet_values = {(zone, period): int(values[u_idx[(zone, period)]]) for zone in zones for period in periods}
        closing_values = {(zone, period): int(values[inv_idx[(zone, period)]]) for zone in zones for period in periods}
        opening = {zone: int(model.initial_inventory_by_zone[zone]) for zone in zones}
        for lane in lanes:
            lead = travel_periods[lane.lane_id]
            for period in periods:
                units = departures[(lane.lane_id, period)]
                if units <= 0:
                    continue
                arrival = period + lead
                cost = units * float(lane.cost_per_unit_toman)
                total_transfer_cost += cost
                if arrival > model.horizon_periods:
                    in_transit += units
                decisions.append({
                    "lane_id": lane.lane_id,
                    "origin_zone_id": lane.origin_zone_id,
                    "destination_zone_id": lane.destination_zone_id,
                    "departure_period": period,
                    "arrival_period": arrival,
                    "travel_time_periods": lead,
                    "units": units,
                    "total_transfer_cost_toman": cost,
                })
        for zone in zones:
            for period in periods:
                arrivals = sum(
                    departures[(lane.lane_id, period - travel_periods[lane.lane_id])]
                    for lane in lanes
                    if lane.destination_zone_id == zone
                    and period - travel_periods[lane.lane_id] >= 1
                )
                outbound = sum(
                    departures[(lane.lane_id, period)]
                    for lane in lanes if lane.origin_zone_id == zone
                )
                demand_row = demand_map.get((zone, period))
                demand_units = int(demand_row.demand_units) if demand_row is not None else 0
                unmet_units = unmet_values[(zone, period)]
                served_units = demand_units - unmet_units
                penalty_cost = unmet_units * (float(demand_row.unmet_penalty_per_unit_toman) if demand_row else 0.0)
                total_unmet += unmet_units
                total_unmet_penalty += penalty_cost
                closing = closing_values[(zone, period)]
                total_holding_cost += closing * float(model.holding_cost_per_unit_period_toman)
                balances.append({
                    "zone_id": zone,
                    "period": period,
                    "opening_inventory": opening[zone],
                    "inbound_units": arrivals,
                    "served_demand_units": served_units,
                    "outbound_units": outbound,
                    "closing_inventory": closing,
                })
                if closing != opening[zone] + arrivals - served_units - outbound:
                    raise RuntimeError(f"solver inventory balance failed for zone={zone}, period={period}")
                outcomes.append({
                    "zone_id": zone,
                    "period": period,
                    "demand_units": demand_units,
                    "served_units": served_units,
                    "unmet_units": unmet_units,
                    "unmet_penalty_toman": penalty_cost,
                })
                opening[zone] = closing
        objective = total_transfer_cost + total_unmet_penalty + total_holding_cost

    metadata = build_run_metadata(
        model_name="multi_zone_multi_period_integer_asset_rebalancing",
        model_version="0.12.0",
        input_contract_version="0.12.0",
        optimality_scope=(
            "global_milp_optimum_for_time_expanded_multi_zone_asset_flow_model"
            if status == "optimal" else "no_global_optimality_claim"
        ),
        assumptions=[
            f"all inventory and demand units belong to one equipment category: {model.equipment_category}",
            "assets are interchangeable integer units within the declared equipment category",
            "each transfer lane has a fixed travel time rounded up to whole planning periods",
            "transfers depart at the end of the departure period and arrive at the beginning of the arrival period",
            "demand is served at the beginning of each period before new departures",
            "transfer costs are linear per asset unit and lane-period capacities are hard limits",
            "unmet demand is penalized with supplied zone-period unit penalties",
        ],
        limitations=[
            "this model does not assign individual physical asset IDs to aggregate transfer decisions",
            "this model does not route vehicles, schedule drivers or optimize tours",
            "no stochastic demand, uncertain travel time, congestion, transfer failure or loading delay is modeled",
            "demand and penalty inputs must be supplied by an analyst and are not inferred by this optimizer",
        ],
        input_payload=model.model_dump(mode="json"),
        config_payload={"time_limit_seconds": time_limit, "mip_rel_gap": mip_gap, "period_hours": model.period_hours},
        solver_name="scipy.optimize.milp/HiGHS",
        solver_version=_highs_version(),
        termination_status=status,
        solver_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None and isfinite(float(result.mip_gap)) else None,
        time_limit_seconds=time_limit,
    )
    return GeographicRebalancingPlan(
        status=status,
        message=str(result.message),
        objective_cost_toman=objective,
        total_transfer_cost_toman=total_transfer_cost,
        total_unmet_penalty_toman=total_unmet_penalty,
        total_holding_cost_toman=total_holding_cost,
        total_unmet_units=total_unmet,
        transfer_decisions=decisions,
        demand_outcomes=outcomes,
        inventory_balances=balances,
        units_in_transit_at_horizon=in_transit,
        solver_gap=float(result.mip_gap) if getattr(result, "mip_gap", None) is not None and isfinite(float(result.mip_gap)) else None,
        run_metadata=metadata,
    )
