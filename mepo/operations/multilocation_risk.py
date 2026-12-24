"""Scenario analysis for multi-location operations with external service availability.

The underlying physical asset positioning, vehicle routing and transfer
optimization remain in ``mepo.operations.integrated``. This adapter applies
externally estimated service-return availability states and evaluates the
existing optimizer conditionally by scenario. It does not control contractors.
"""
from __future__ import annotations

from hashlib import sha256
import json
from math import isfinite
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from mepo.operations.integrated import (
    IntegratedOperationsPlan,
    IntegratedOperationsScenario,
    solve_integrated_operations,
)
from mepo.schemas import NonNegativeFinite, UnitInterval, build_run_metadata


class MultiLocationRiskContract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class ServiceReturnAvailability(MultiLocationRiskContract):
    asset_id: str = Field(min_length=1)
    # First period opening at which the asset is available to platform planning.
    # horizon_periods + 1 means it remains unavailable throughout this horizon.
    available_from_period: StrictInt = Field(ge=1)


class MultiLocationServiceScenario(MultiLocationRiskContract):
    scenario_id: str = Field(min_length=1)
    probability: UnitInterval
    asset_availability: list[ServiceReturnAvailability]


class MultiLocationScenarioResult(MultiLocationRiskContract):
    scenario_id: str
    probability: UnitInterval
    status: str
    objective_cost_toman: float | None
    served_units: StrictInt = Field(ge=0)
    unmet_units: StrictInt = Field(ge=0)
    purchased_asset_count: StrictInt = Field(ge=0)
    moved_asset_count: StrictInt = Field(ge=0)
    asset_return_availability: list[ServiceReturnAvailability]
    plan: IntegratedOperationsPlan


class MultiLocationRiskReport(MultiLocationRiskContract):
    scenario_id: str
    data_provenance: Literal["observed", "mixed", "synthetic"]
    data_provenance_note: str
    scenario_count: StrictInt = Field(ge=1)
    probability_mass: UnitInterval
    probability_mass_feasible: UnitInterval
    expected_objective_cost_conditional_feasible_toman: float | None
    expected_served_units: NonNegativeFinite
    expected_unmet_units: NonNegativeFinite
    worst_case_unmet_units: StrictInt = Field(ge=0)
    scenario_results: list[MultiLocationScenarioResult]
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    run_metadata: dict[str, Any]


def _hash(payload: object) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def evaluate_multilocation_service_scenarios(
    base_scenario: IntegratedOperationsScenario | dict[str, Any],
    service_scenarios: list[MultiLocationServiceScenario | dict[str, Any]],
) -> MultiLocationRiskReport:
    """Run the existing multi-location optimizer under explicit service-return states.

    Each scenario is solved with its own realized availability state. These are
    scenario-conditional/perfect-information analyses; they are not one
    nonanticipative purchase-and-movement policy selected before uncertainty.
    """
    base = base_scenario if isinstance(base_scenario, IntegratedOperationsScenario) else IntegratedOperationsScenario.model_validate(base_scenario)
    scenarios = [row if isinstance(row, MultiLocationServiceScenario) else MultiLocationServiceScenario.model_validate(row) for row in service_scenarios]
    if not scenarios:
        raise ValueError("at least one multi-location service scenario is required")
    ids = [row.scenario_id for row in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("multi-location service scenario IDs must be unique")
    total_probability = sum(float(row.probability) for row in scenarios)
    if abs(total_probability - 1.0) > 1e-8:
        raise ValueError("multi-location service scenario probabilities must sum to one")

    assets = {row.asset_id: row for row in base.assets}
    horizon = int(base.horizon_periods)
    results: list[MultiLocationScenarioResult] = []
    expected_served = 0.0
    expected_unmet = 0.0
    feasible_mass = 0.0
    weighted_objective = 0.0
    worst_unmet = 0

    for uncertainty in sorted(scenarios, key=lambda row: row.scenario_id):
        availability_ids = [row.asset_id for row in uncertainty.asset_availability]
        if len(availability_ids) != len(set(availability_ids)):
            raise ValueError(f"{uncertainty.scenario_id}: duplicate asset availability rows")
        unknown = sorted(set(availability_ids) - set(assets))
        if unknown:
            raise ValueError(f"{uncertainty.scenario_id}: unknown asset IDs {unknown}")
        if any(row.available_from_period > horizon + 1 for row in uncertainty.asset_availability):
            raise ValueError(f"{uncertainty.scenario_id}: asset availability period exceeds horizon + 1")

        availability_map = {row.asset_id: int(row.available_from_period) for row in uncertainty.asset_availability}
        payload = base.model_dump(mode="python")
        for asset_payload in payload["assets"]:
            period = availability_map.get(asset_payload["asset_id"])
            if period is None:
                continue
            if asset_payload["purchase_candidate"]:
                raise ValueError("external service availability cannot be attached to a future purchase candidate")
            offset = (period - 1) * float(base.period_hours) * 60.0
            asset_payload["available_from_min"] = max(float(asset_payload["available_from_min"]), offset)
        payload["scenario_id"] = f"{base.scenario_id}__service_{uncertainty.scenario_id}"
        conditional = IntegratedOperationsScenario.model_validate(payload)
        plan = solve_integrated_operations(conditional)
        p = float(uncertainty.probability)
        if plan.status in {"optimal", "feasible_limit"}:
            feasible_mass += p
            if plan.objective_cost_toman is not None:
                weighted_objective += p * float(plan.objective_cost_toman)
        served = int(plan.total_served_units)
        unmet = int(plan.total_unmet_units)
        expected_served += p * served
        expected_unmet += p * unmet
        worst_unmet = max(worst_unmet, unmet)
        results.append(MultiLocationScenarioResult(
            scenario_id=uncertainty.scenario_id,
            probability=uncertainty.probability,
            status=plan.status,
            objective_cost_toman=plan.objective_cost_toman,
            served_units=served,
            unmet_units=unmet,
            purchased_asset_count=int(plan.purchased_asset_count),
            moved_asset_count=int(plan.moved_asset_count),
            asset_return_availability=uncertainty.asset_availability,
            plan=plan,
        ))

    expected_objective = weighted_objective / feasible_mass if feasible_mass > 0 else None
    input_payload = {
        "base_scenario": base.model_dump(mode="json"),
        "service_scenarios": [row.model_dump(mode="json") for row in scenarios],
    }
    metadata = build_run_metadata(
        model_name="multi_location_operations_under_external_service_availability_scenarios",
        optimality_scope="existing integrated multi-location operations MILP solved conditionally for each exogenous service-return scenario",
        assumptions=[
            "service-return availability is supplied as an external asset-level state",
            "an asset becomes available at a planning-period opening",
            "each scenario is optimized conditionally with its realized availability state",
            "probability-weighted outputs summarize conditional scenario plans",
        ],
        limitations=[
            "conditional plans are perfect-information comparisons, not a single nonanticipative policy",
            "only service cases already affecting horizon-start availability are represented by this adapter",
            "no contractor capacity, queue, technician or repair execution decision is optimized",
        ],
        input_payload=input_payload,
        config_payload={"scenario_count": len(scenarios)},
        model_version="0.28.0",
    )
    warnings = []
    if feasible_mass < 1.0 - 1e-8:
        warnings.append("At least one service-availability scenario did not return an optimal/feasible plan.")
    warnings.append("Scenario-specific plans use perfect information and must not be interpreted as a single implementable policy.")
    warnings.append("Outsourced-service availability is an external state input; contractor operations are not optimized.")
    return MultiLocationRiskReport(
        scenario_id=base.scenario_id,
        data_provenance=base.data_provenance,
        data_provenance_note=base.data_provenance_note,
        scenario_count=len(results),
        probability_mass=total_probability,
        probability_mass_feasible=feasible_mass,
        expected_objective_cost_conditional_feasible_toman=expected_objective,
        expected_served_units=expected_served,
        expected_unmet_units=expected_unmet,
        worst_case_unmet_units=worst_unmet,
        scenario_results=results,
        input_sha256=_hash(input_payload),
        warnings=warnings,
        limitations=[
            "multi-location outcomes are conditional optimization results, not causal effects",
            "assets released mid-period are only available from the declared period opening",
            "no live customer service or repair execution is provided",
        ],
        run_metadata=metadata,
    )
