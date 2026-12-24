from __future__ import annotations

import pytest

from mepo.operations.risk_capacity import (
    RiskAwareCapacityScenario,
    RiskCapacityPeriodDemand,
    RiskCapacityPeriodState,
    RiskCapacitySegment,
    RiskCapacityUncertaintyScenario,
    solve_risk_aware_capacity,
)


def scenario(*, budget=100.0, risk_weight=0.2, annual_discount_rate=0.0):
    segment = RiskCapacitySegment(
        segment_id="OXY-CENTRAL",
        equipment_category="oxygen_concentrator",
        location_id="central",
        initial_owned_units=1,
        existing_retirements_by_period=[0, 1],
        max_purchase_units_per_order=1,
        purchase_lead_periods=0,
        useful_life_periods=2,
        acquisition_cost_per_unit_toman=40,
        terminal_residual_value_per_unit_toman=0,
        fixed_owned_cost_per_unit_period_toman=2,
        platform_contribution_per_fulfilled_unit_toman=20,
        unmet_demand_penalty_per_unit_toman=50,
        commitment_shortfall_penalty_per_unit_toman=200,
    )
    demand = [
        RiskCapacityPeriodDemand(
            segment_id="OXY-CENTRAL", period=1, owned_demand_units=0,
            committed_rental_units=1,
        ),
        RiskCapacityPeriodDemand(
            segment_id="OXY-CENTRAL", period=2, owned_demand_units=1,
            committed_rental_units=0,
            third_party_demand_units=3,
            third_party_capacity_units=1,
        ),
    ]
    states = [
        RiskCapacityUncertaintyScenario(
            scenario_id="normal", probability=0.9,
            states=[
                RiskCapacityPeriodState(segment_id="OXY-CENTRAL", period=1, failed_owned_units=0, outsourced_service_unavailable_units=0),
                RiskCapacityPeriodState(segment_id="OXY-CENTRAL", period=2, failed_owned_units=0, outsourced_service_unavailable_units=0),
            ],
        ),
        RiskCapacityUncertaintyScenario(
            scenario_id="service_stress", probability=0.1,
            states=[
                RiskCapacityPeriodState(segment_id="OXY-CENTRAL", period=1, failed_owned_units=0, outsourced_service_unavailable_units=1),
                RiskCapacityPeriodState(segment_id="OXY-CENTRAL", period=2, failed_owned_units=0, outsourced_service_unavailable_units=0),
            ],
        ),
    ]
    return RiskAwareCapacityScenario(
        scenario_id="risk-capacity-test",
        horizon_periods=2,
        capital_budget_toman=budget,
        annual_discount_rate=annual_discount_rate,
        periods_per_year=1,
        cvar_confidence_level=0.9,
        risk_aversion_weight=risk_weight,
        data_provenance="synthetic",
        data_provenance_note="Deterministic unit-test fixture only.",
        service_calibration_reference="synthetic-0.26-profile",
        reliability_calibration_reference="synthetic-asset-reliability-profile",
        segments=[segment],
        period_demand=demand,
        uncertainty_scenarios=states,
    )


def test_solver_shares_purchase_decisions_across_risk_scenarios():
    result = solve_risk_aware_capacity(scenario())
    assert result.status == "optimal"
    assert [(row.segment_id, row.order_period, row.units) for row in result.purchase_decisions] == [
        ("OXY-CENTRAL", 1, 1)
    ]
    assert result.total_purchase_capex_toman == pytest.approx(40)
    assert result.expected_commitment_shortfall_units == pytest.approx(0)
    assert result.expected_owned_unmet_units == pytest.approx(0)
    assert result.expected_third_party_unmet_units == pytest.approx(2)
    assert result.discounted_service_loss_cvar_toman == pytest.approx(0)
    assert result.data_provenance == "synthetic"


def test_capital_budget_can_force_capacity_shortfall_without_false_infeasibility():
    result = solve_risk_aware_capacity(scenario(budget=0))
    assert result.status == "optimal"
    assert result.purchase_decisions == []
    assert result.expected_commitment_shortfall_units > 0


def test_scenario_probabilities_must_sum_to_one():
    model = scenario().model_dump(mode="python")
    model["uncertainty_scenarios"][0]["probability"] = 0.8
    with pytest.raises(ValueError, match="probabilities must sum to 1"):
        RiskAwareCapacityScenario.model_validate(model)


def test_risk_states_must_cover_every_segment_period():
    model = scenario().model_dump(mode="python")
    model["uncertainty_scenarios"][0]["states"].pop()
    with pytest.raises(ValueError, match="explicitly cover every segment and period"):
        RiskAwareCapacityScenario.model_validate(model)


def test_commitment_penalty_must_preserve_commitment_priority():
    model = scenario().model_dump(mode="python")
    model["segments"][0]["commitment_shortfall_penalty_per_unit_toman"] = 60
    with pytest.raises(ValueError, match="commitment shortfall penalty must exceed"):
        RiskAwareCapacityScenario.model_validate(model)


def test_annual_discount_rate_changes_future_cash_value_and_reports_both_bases():
    undiscounted = solve_risk_aware_capacity(scenario(annual_discount_rate=0.0))
    discounted = solve_risk_aware_capacity(scenario(annual_discount_rate=0.1))

    assert discounted.total_purchase_capex_toman == pytest.approx(undiscounted.total_purchase_capex_toman)
    assert discounted.discounted_purchase_capex_toman == pytest.approx(undiscounted.discounted_purchase_capex_toman)
    assert discounted.expected_contribution_toman == pytest.approx(undiscounted.expected_contribution_toman)
    assert discounted.expected_discounted_contribution_toman < undiscounted.expected_discounted_contribution_toman
    assert discounted.discounted_fixed_owned_cost_toman <= discounted.total_fixed_owned_cost_toman
    assert discounted.objective_cost_toman != pytest.approx(undiscounted.objective_cost_toman)


def test_cvar_risk_aversion_prices_the_tail_loss_threshold():
    risk_averse = solve_risk_aware_capacity(scenario(budget=0, risk_weight=0.5))
    risk_neutral = solve_risk_aware_capacity(scenario(budget=0, risk_weight=0.0))

    assert risk_averse.status == "optimal"
    assert risk_averse.discounted_service_loss_cvar_toman is not None
    assert risk_averse.discounted_service_loss_cvar_toman > 0
    assert risk_averse.objective_cost_toman > risk_neutral.objective_cost_toman


def test_negative_existing_retirements_are_rejected():
    model = scenario().model_dump(mode="python")
    model["segments"][0]["existing_retirements_by_period"] = [0, -1]
    with pytest.raises(ValueError, match="cannot contain negative values"):
        RiskAwareCapacityScenario.model_validate(model)


def test_exogenous_outage_cannot_exceed_remaining_initial_fleet():
    model = scenario().model_dump(mode="python")
    model["uncertainty_scenarios"][0]["states"][0]["failed_owned_units"] = 2
    with pytest.raises(ValueError, match="unavailable units exceed remaining initial owned units"):
        RiskAwareCapacityScenario.model_validate(model)
