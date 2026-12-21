from __future__ import annotations

import pytest

from mepo.economics.maintenance import MaintenanceDecisionScenario, evaluate_maintenance_decisions


def _scenario(**updates):
    payload = {
        "scenario_id": "synthetic-maintenance-decision",
        "horizon_months": 12,
        "monthly_required_operating_hours": 100.0,
        "annual_discount_rate": 0.0,
        "minimum_expected_availability_fraction": None,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic decision fixture; no measured asset performance",
        "alternatives": [
            {
                "asset_id": "ASSET-1", "option_id": "continue-current", "action_kind": "continue",
                "failure_rate_per_1000_operating_hours": 10.0,
                "expected_repair_cost_per_failure_toman": 100_000.0,
                "expected_repair_duration_hours": 4.0,
                "downtime_opportunity_cost_per_hour_toman": 1_000.0,
                "analyst_assumption_note": "Observed baseline rate and costs supplied for test",
            },
            {
                "asset_id": "ASSET-1", "option_id": "repair-current", "action_kind": "repair",
                "upfront_action_cost_toman": 300_000.0,
                "scheduled_downtime_hours": 20.0,
                "failure_rate_per_1000_operating_hours": 2.0,
                "expected_repair_cost_per_failure_toman": 80_000.0,
                "expected_repair_duration_hours": 2.0,
                "downtime_opportunity_cost_per_hour_toman": 1_000.0,
                "analyst_assumption_note": "Post-repair failure rate is an explicit scenario assumption, not a causal estimate",
            },
            {
                "asset_id": "ASSET-1", "option_id": "replace-unit", "action_kind": "replace",
                "replacement_capex_toman": 800_000.0,
                "scheduled_downtime_hours": 10.0,
                "failure_rate_per_1000_operating_hours": 1.0,
                "expected_repair_cost_per_failure_toman": 50_000.0,
                "expected_repair_duration_hours": 2.0,
                "downtime_opportunity_cost_per_hour_toman": 1_000.0,
                "terminal_residual_value_toman": 250_000.0,
                "analyst_assumption_note": "New-unit rate and horizon-end residual are explicit scenario assumptions",
            },
        ],
    }
    payload.update(updates)
    return payload


def test_expected_cost_model_selects_repair_when_it_is_cheaper_than_continue_and_replace():
    report = evaluate_maintenance_decisions(_scenario())
    decision = report.decisions[0]
    assert decision.status == "recommendation_available"
    assert decision.baseline_option_id == "continue-current"
    assert decision.recommended_option_id == "repair-current"
    assert decision.recommended_action_kind == "repair"
    assert decision.expected_cost_savings_vs_continue_toman > 0
    evaluations = {x.option_id: x for x in decision.option_evaluations}
    assert evaluations["continue-current"].expected_failure_count == pytest.approx(12.0)
    assert evaluations["repair-current"].expected_failure_count == pytest.approx(2.36)
    assert evaluations["repair-current"].expected_total_downtime_hours == pytest.approx(24.72)
    assert evaluations["replace-unit"].terminal_residual_value_pv_toman == pytest.approx(250_000.0)


def test_minimum_availability_floor_can_change_the_lowest_cost_action():
    report = evaluate_maintenance_decisions(_scenario(minimum_expected_availability_fraction=0.98))
    decision = report.decisions[0]
    assert decision.recommended_option_id == "replace-unit"
    assert decision.recommended_expected_availability_fraction >= 0.98


def test_no_option_meets_availability_floor_returns_no_recommendation():
    report = evaluate_maintenance_decisions(_scenario(minimum_expected_availability_fraction=0.9999))
    decision = report.decisions[0]
    assert decision.status == "no_option_meets_availability_floor"
    assert decision.recommended_option_id is None
    assert decision.recommended_action_kind is None


def test_monthly_discounting_and_terminal_value_are_applied():
    report = evaluate_maintenance_decisions(_scenario(annual_discount_rate=0.12))
    decision = report.decisions[0]
    replacement = next(x for x in decision.option_evaluations if x.option_id == "replace-unit")
    assert replacement.terminal_residual_value_pv_toman < 250_000.0
    assert replacement.replacement_capex_toman == pytest.approx(800_000.0)


def test_duplicate_or_missing_continue_baselines_are_rejected():
    payload = _scenario()
    payload["alternatives"] = payload["alternatives"][1:]
    with pytest.raises(ValueError, match="exactly one continue baseline"):
        MaintenanceDecisionScenario.model_validate(payload)
    payload = _scenario()
    payload["alternatives"].append(dict(payload["alternatives"][0]))
    payload["alternatives"][-1]["option_id"] = "continue-duplicate"
    with pytest.raises(ValueError, match="exactly one continue baseline"):
        MaintenanceDecisionScenario.model_validate(payload)


def test_action_specific_cost_contracts_are_enforced():
    payload = _scenario()
    payload["alternatives"][1]["replacement_capex_toman"] = 100.0
    with pytest.raises(ValueError, match="repair option cannot include replacement_capex_toman"):
        MaintenanceDecisionScenario.model_validate(payload)
    payload = _scenario()
    payload["alternatives"][0]["upfront_action_cost_toman"] = 10.0
    with pytest.raises(ValueError, match="continue option cannot include"):
        MaintenanceDecisionScenario.model_validate(payload)


def test_negative_npv_cost_is_supported_when_terminal_residual_exceeds_cost():
    payload = _scenario()
    for option in payload["alternatives"]:
        option["failure_rate_per_1000_operating_hours"] = 0.0
        option["expected_repair_cost_per_failure_toman"] = 0.0
        option["expected_repair_duration_hours"] = 0.0
    payload["alternatives"][0]["terminal_residual_value_toman"] = 2_000_000.0
    report = evaluate_maintenance_decisions(payload)
    baseline = next(x for x in report.decisions[0].option_evaluations if x.option_id == "continue-current")
    assert baseline.expected_total_cost_npv_toman == pytest.approx(-2_000_000.0)


def test_baseline_helper_uses_observed_reliability_and_requires_missing_mttr_override():
    from mepo.economics.maintenance import continue_alternative_from_reliability_estimate
    from mepo.economics.reliability import AssetReliabilityEstimate

    estimate = AssetReliabilityEstimate(
        asset_id="ASSET-9", equipment_category="wheelchair", model_name="WC-A", channel="owned_listing",
        exposure_hours=1000, total_service_downtime_hours=20, operating_exposure_hours=980,
        repair_failure_count=2, completed_repair_count=1, ongoing_repair_count=1,
        cancelled_service_event_count=0, mean_time_between_failures_hours=490,
        failure_rate_per_1000_operating_hours=2.040816,
        failure_rate_ci_lower_per_1000_hours=0.2, failure_rate_ci_upper_per_1000_hours=7.0,
        mtbf_ci_lower_hours=142.857, mtbf_ci_upper_hours=5000,
        operational_availability_fraction=0.98, mean_time_to_repair_hours=5.0,
        median_repair_duration_hours=5.0, p90_repair_duration_hours=5.0, warnings=[],
    )
    option = continue_alternative_from_reliability_estimate(
        "ASSET-9", "continue-observed", estimate,
        expected_repair_cost_per_failure_toman=80_000,
        downtime_opportunity_cost_per_hour_toman=500,
        analyst_assumption_note="Use actual maintenance cost average",
        failure_rate_basis="upper_confidence_bound",
    )
    assert option.failure_rate_per_1000_operating_hours == pytest.approx(7.0)
    assert option.expected_repair_duration_hours == pytest.approx(5.0)
    assert "upper_confidence_bound" in option.analyst_assumption_note

    no_mttr = estimate.model_copy(update={"mean_time_to_repair_hours": None})
    with pytest.raises(ValueError, match="no completed repair duration was observed"):
        continue_alternative_from_reliability_estimate(
            "ASSET-9", "continue-no-mttr", no_mttr,
            expected_repair_cost_per_failure_toman=80_000,
            downtime_opportunity_cost_per_hour_toman=500,
            analyst_assumption_note="Explicit note",
        )


def test_maintenance_decision_report_matches_published_json_schema():
    import json
    from pathlib import Path
    from jsonschema import validate

    report = evaluate_maintenance_decisions(_scenario())
    schema_path = Path("schemas/economics/maintenance_decision_report.schema.json")
    if schema_path.exists():
        validate(report.model_dump(mode="json"), json.loads(schema_path.read_text(encoding="utf-8")))
