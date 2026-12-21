from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import json

import pytest
from jsonschema import validate

from examples.operations.build_toy_integrated_operations import build_scenario
from mepo.economics.lifecycle import (
    AssetLifecycleProfile,
    build_lifecycle_valuation_report,
    value_asset_lifecycle,
)
from mepo.operations.integrated import IntegratedOperationsScenario, solve_integrated_operations


def _profile(**overrides) -> dict:
    value = {
        "asset_id": "OXY-OWNED-CANDIDATE-001",
        "acquisition_cost_toman": 1_400_000.0,
        "installation_commissioning_cost_toman": 100_000.0,
        "useful_life_months": 60,
        "residual_value_toman": 100_000.0,
        "annual_discount_rate": 0.25,
        "planned_maintenance_cost_per_month_toman": 30_000.0,
        "expected_repair_cost_per_month_toman": 15_000.0,
        "insurance_cost_per_month_toman": 5_000.0,
        "expected_downtime_hours_per_month": 6.0,
        "downtime_opportunity_cost_per_hour_toman": 1_000.0,
        "end_of_life_disposal_cost_toman": 10_000.0,
    }
    value.update(overrides)
    return value


def _purchase_scenario() -> dict:
    payload = build_scenario().model_dump(mode="json")
    payload["scenario_id"] = "synthetic_lifecycle_purchase_choice"
    payload["lanes"] = []
    payload["assets"] = [
        {
            "asset_id": "OXY-3P-EXISTING-001", "equipment_category": "oxygen_concentrator",
            "initial_zone_id": "ZONE-B", "channel": "third_party_listing", "owner_id": "OWNER-1",
            "platform_net_contribution_per_rental_toman": 100_000.0,
            "transfer_authorized": False, "vehicle_load_units": 1.0,
        },
        {
            "asset_id": "OXY-OWNED-CANDIDATE-001", "equipment_category": "oxygen_concentrator",
            "initial_zone_id": "ZONE-B", "channel": "owned_listing", "owner_id": None,
            "platform_net_contribution_per_rental_toman": 450_000.0,
            "transfer_authorized": True, "vehicle_load_units": 1.0,
            "purchase_candidate": True, "available_from_period": 1,
            "purchase_cost_toman": 1_400_000.0,
        },
    ]
    payload["initial_inventory_by_zone"] = {"ZONE-A": 0, "ZONE-B": 1}
    payload["owner_transfer_capacity_per_period"] = {}
    payload["capital_budget_toman"] = 1_500_000.0
    payload["demand"] = [
        {
            "zone_id": zone, "period": period,
            "demand_units": 1 if (zone, period) == ("ZONE-B", 1) else 0,
            "unmet_penalty_per_unit_toman": 2_000_000.0,
            "rental_duration_periods": 1,
        }
        for period in (1, 2) for zone in ("ZONE-A", "ZONE-B")
    ]
    payload["lifecycle_profiles"] = [_profile()]
    return payload


def test_zero_discount_rate_uses_simple_average_lifecycle_cost_and_terminal_values():
    profile = _profile(
        acquisition_cost_toman=120_000.0,
        installation_commissioning_cost_toman=0.0,
        useful_life_months=12,
        residual_value_toman=12_000.0,
        annual_discount_rate=0.0,
        planned_maintenance_cost_per_month_toman=1_000.0,
        expected_repair_cost_per_month_toman=500.0,
        insurance_cost_per_month_toman=0.0,
        expected_downtime_hours_per_month=2.0,
        downtime_opportunity_cost_per_hour_toman=100.0,
        end_of_life_disposal_cost_toman=6_000.0,
    )
    result = value_asset_lifecycle(profile)
    # Total undiscounted lifecycle cost = 120k + 12*(1.7k) + 6k - 12k = 134.4k.
    assert result.lifecycle_npv_cost_toman == pytest.approx(134_400.0)
    assert result.equivalent_monthly_ownership_cost_toman == pytest.approx(11_200.0)
    assert result.straight_line_economic_depreciation_per_month_toman == pytest.approx(9_000.0)
    assert result.downtime_pv_toman == pytest.approx(2_400.0)


def test_discounted_lifecycle_valuation_is_reproducible_and_hashes_inputs():
    profile = AssetLifecycleProfile.model_validate(_profile())
    first = value_asset_lifecycle(profile)
    second = value_asset_lifecycle(profile.model_dump(mode="json"))
    assert first == second
    assert first.calculation_hash == second.calculation_hash
    assert first.lifecycle_npv_cost_toman > first.initial_capex_toman
    assert first.equivalent_daily_ownership_cost_toman > 0


def test_invalid_residual_value_and_downtime_are_rejected():
    with pytest.raises(ValueError, match="residual_value_toman"):
        AssetLifecycleProfile.model_validate(_profile(residual_value_toman=2_000_000.0))
    with pytest.raises(ValueError, match="expected_downtime_hours_per_month"):
        AssetLifecycleProfile.model_validate(_profile(expected_downtime_hours_per_month=800.0))


def test_integrated_lifecycle_cost_replaces_week_scale_upfront_capex_charge():
    scenario = IntegratedOperationsScenario.model_validate(_purchase_scenario())
    plan = solve_integrated_operations(scenario)
    assert plan.status == "optimal"
    assert plan.lifecycle_mode == "equivalent_daily_ownership_cost"
    assert plan.purchased_asset_count == 1
    assert plan.purchase_decisions[0].asset_id == "OXY-OWNED-CANDIDATE-001"
    assert plan.purchase_capex_toman == pytest.approx(1_500_000.0)
    assert plan.purchase_cost_toman == pytest.approx(0.0)
    profile_value = value_asset_lifecycle(scenario.lifecycle_profiles[0])
    expected_horizon_cost = profile_value.equivalent_daily_ownership_cost_toman * scenario.horizon_periods
    assert plan.lifecycle_ownership_cost_toman == pytest.approx(expected_horizon_cost)
    assert plan.economic_depreciation_toman > 0
    assert plan.objective_cost_toman == pytest.approx(
        plan.lifecycle_ownership_cost_toman + plan.vehicle_route_cost_toman
        + plan.non_vehicle_transfer_cost_toman + plan.unmet_penalty_toman
        - plan.platform_service_contribution_toman
    )
    assert plan.economic_depreciation_toman not in (
        plan.objective_cost_toman, plan.lifecycle_ownership_cost_toman
    )


def test_capital_budget_includes_installation_commissioning_cost():
    payload = _purchase_scenario()
    payload["capital_budget_toman"] = 1_499_999.0
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert plan.status == "optimal"
    assert plan.purchased_asset_count == 0
    assert plan.purchase_capex_toman == 0
    assert plan.total_unmet_units == 0  # the third-party asset can serve the demand


def test_lifecycle_mode_requires_profiles_for_every_purchase_candidate():
    payload = _purchase_scenario()
    payload["assets"].append({
        "asset_id": "OXY-OWNED-CANDIDATE-002", "equipment_category": "oxygen_concentrator",
        "initial_zone_id": "ZONE-B", "channel": "owned_listing", "owner_id": None,
        "platform_net_contribution_per_rental_toman": 450_000.0,
        "transfer_authorized": True, "vehicle_load_units": 1.0,
        "purchase_candidate": True, "available_from_period": 1,
        "purchase_cost_toman": 1_400_000.0,
    })
    with pytest.raises(ValueError, match="requires a profile for every purchase candidate"):
        IntegratedOperationsScenario.model_validate(payload)


def test_lifecycle_profile_must_match_candidate_acquisition_cost():
    payload = _purchase_scenario()
    payload["lifecycle_profiles"][0]["acquisition_cost_toman"] = 1_300_000.0
    with pytest.raises(ValueError, match="must match purchase_cost_toman"):
        IntegratedOperationsScenario.model_validate(payload)


def test_lifecycle_valuation_report_matches_json_schema():
    report = build_lifecycle_valuation_report([_profile()])
    schema_path = Path("schemas/economics/asset_lifecycle_valuation_report.schema.json")
    if schema_path.exists():
        validate(report.model_dump(mode="json"), json.loads(schema_path.read_text(encoding="utf-8")))
    assert len(report.valuations) == 1
    assert report.run_metadata["model_name"] == "asset_lifecycle_economics"


def test_higher_expected_repairs_can_reverse_owned_purchase_preference():
    payload = _purchase_scenario()
    payload["lifecycle_profiles"][0]["expected_repair_cost_per_month_toman"] = 6_000_000.0
    plan = solve_integrated_operations(IntegratedOperationsScenario.model_validate(payload))
    assert plan.status == "optimal"
    assert plan.purchased_asset_count == 0
    assert plan.total_served_units == 1
    assert plan.platform_service_contribution_toman == pytest.approx(100_000.0)


def test_lifecycle_integrated_plan_matches_published_json_schema():
    scenario = IntegratedOperationsScenario.model_validate(_purchase_scenario())
    plan = solve_integrated_operations(scenario)
    schema_path = Path("schemas/integrated_operations/integrated_operations_plan.schema.json")
    validate(plan.model_dump(mode="json"), json.loads(schema_path.read_text(encoding="utf-8")))
