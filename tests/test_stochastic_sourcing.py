from __future__ import annotations

from itertools import product
import pytest
from pydantic import ValidationError

from mepo.economics.portfolio import solve_asset_portfolio
from mepo.economics.stochastic_sourcing import (
    IntegratedSourcingScenario,
    solve_integrated_sourcing,
    _weighted_cvar_shortfall,
)


def _cohort(
    cohort_id: str,
    channel: str,
    demand: int,
    rent: float,
    *,
    start: int = 1,
    release: int = 2,
):
    return {
        "cohort_id": cohort_id,
        "segment_id": "seg-a",
        "channel": channel,
        "demand_units": demand,
        "start_day": start,
        "return_day_exclusive": release,
        "asset_release_day_exclusive": release,
        "rental_amount_per_unit_toman": rent,
        "delivery_fee_collected_per_unit_toman": 0.0,
        "logistics_cost_per_unit_toman": 0.0,
        "platform_service_cost_per_unit_toman": 0.0,
        "expected_risk_cost_per_unit_toman": 0.0,
        "minimum_fulfilment_rate": 0.0,
    }


def tiny_stochastic_scenario(risk_weight: float = 0.0):
    return {
        "scenario_id": "tiny-stochastic",
        "horizon_days": 3,
        "annual_discount_rate": 0.0,
        "capital_budget_toman": 100.0,
        "payment_processor_fee_rate": 0.0,
        "delivery_fee_treatment": "gross_principal",
        "data_provenance": "synthetic",
        "data_provenance_note": "Tiny hand-checkable synthetic test only.",
        "risk_aversion_weight": risk_weight,
        "shortfall_target_npv_toman": 0.0,
        "cvar_confidence_level": 0.95,
        "segments": [{
            "segment_id": "seg-a",
            "equipment_category": "test-equipment",
            "location_id": "zone-a",
            "initial_owned_units": 0,
            "max_new_purchase_units": 1,
            "acquisition_cost_per_unit_toman": 100.0,
            "purchase_lead_days": 0,
            "useful_life_days": 100,
            "terminal_residual_value_per_new_unit_toman": 0.0,
            "fixed_owned_cost_per_unit_per_day_toman": 0.0,
            "maintenance_unavailable_owned_units_by_day": [0, 0, 0],
            "commission_rate": 0.15,
        }],
        "uncertainty_states": [
            {
                "state_id": "high-owned-demand",
                "probability": 0.5,
                "third_party_capacity": [{"segment_id": "seg-a", "available_units_by_day": [0, 0, 0]}],
                "demand_cohorts": [_cohort("owned-high", "owned_listing", 1, 300.0)],
            },
            {
                "state_id": "third-party-demand",
                "probability": 0.5,
                "third_party_capacity": [{"segment_id": "seg-a", "available_units_by_day": [1, 1, 1]}],
                "demand_cohorts": [_cohort("third-party-low", "third_party_listing", 1, 1000.0)],
            },
        ],
    }


def test_two_stage_model_uses_one_common_purchase_and_scenario_recourse():
    plan = solve_integrated_sourcing(tiny_stochastic_scenario())
    assert plan.status == "optimal"
    assert plan.segment_decisions[0].recommended_new_purchase_units == 1
    assert plan.expected_npv_toman == pytest.approx(125.0)
    assert plan.baseline_expected_npv_toman == pytest.approx(75.0)
    assert plan.incremental_expected_npv_from_purchases_toman == pytest.approx(50.0)
    allocations = {(x.state_id, x.channel): x for x in plan.cohort_allocations}
    assert allocations[("high-owned-demand", "owned_listing")].fulfilled_units == 1
    assert allocations[("third-party-demand", "third_party_listing")].fulfilled_units == 1
    assert sum(x.probability for x in plan.state_outcomes) == pytest.approx(1.0)


def test_cvar_penalty_can_reject_positive_expected_npv_purchase():
    payload = tiny_stochastic_scenario(risk_weight=1.0)
    payload["uncertainty_states"][1]["demand_cohorts"] = []
    payload["uncertainty_states"][1]["third_party_capacity"][0]["available_units_by_day"] = [0, 0, 0]
    plan = solve_integrated_sourcing(payload)
    assert plan.status == "optimal"
    # The purchase has positive expected NPV (+50), but creates a 100-Toman
    # downside shortfall in the no-demand state. At lambda=1 it is not selected.
    assert plan.segment_decisions[0].recommended_new_purchase_units == 0
    assert plan.expected_npv_toman == pytest.approx(0.0)
    assert plan.cvar_shortfall_toman == pytest.approx(0.0)


def test_third_party_capacity_does_not_substitute_for_owned_listing_selection():
    payload = tiny_stochastic_scenario()
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["uncertainty_states"] = [{
        "state_id": "owned-choice-only",
        "probability": 1.0,
        "third_party_capacity": [{"segment_id": "seg-a", "available_units_by_day": [5, 5, 5]}],
        "demand_cohorts": [_cohort("fixed-owned-choice", "owned_listing", 1, 300.0)],
    }]
    plan = solve_integrated_sourcing(payload)
    assert plan.status == "optimal"
    allocation = plan.cohort_allocations[0]
    assert allocation.fulfilled_units == 0
    assert allocation.unmet_units == 1


def test_infeasible_scenario_service_floor_is_reported_not_relaxed():
    payload = tiny_stochastic_scenario()
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["uncertainty_states"][0]["demand_cohorts"][0]["minimum_fulfilment_rate"] = 1.0
    plan = solve_integrated_sourcing(payload)
    assert plan.status == "infeasible"
    assert plan.expected_npv_toman is None
    assert plan.cohort_allocations == []


def test_input_rejects_bad_probabilities_negative_maintenance_and_capacity_gaps():
    payload = tiny_stochastic_scenario()
    payload["uncertainty_states"][0]["probability"] = 0.6
    with pytest.raises(ValidationError, match="sum to 1"):
        IntegratedSourcingScenario.model_validate(payload)

    payload = tiny_stochastic_scenario()
    payload["segments"][0]["maintenance_unavailable_owned_units_by_day"][0] = -1
    with pytest.raises(ValidationError):
        IntegratedSourcingScenario.model_validate(payload)

    payload = tiny_stochastic_scenario()
    payload["uncertainty_states"][0]["third_party_capacity"] = []
    with pytest.raises(ValidationError, match="cover every segment"):
        IntegratedSourcingScenario.model_validate(payload)


def test_weighted_cvar_shortfall_respects_probability_mass_at_var():
    # Losses 0 with p=.5 and 100 with p=.5: every upper-tail confidence >=.5
    # has CVaR 100, including a VaR point with a probability atom.
    assert _weighted_cvar_shortfall([100.0, -100.0], [0.5, 0.5], 0.0, 0.95) == pytest.approx(100.0)


def test_small_instance_matches_independent_brute_force_oracle():
    payload = tiny_stochastic_scenario()
    payload["capital_budget_toman"] = 200.0
    payload["segments"][0]["max_new_purchase_units"] = 2
    payload["segments"][0]["acquisition_cost_per_unit_toman"] = 70.0
    payload["uncertainty_states"][0]["demand_cohorts"][0]["demand_units"] = 2
    payload["uncertainty_states"][1]["demand_cohorts"][0]["demand_units"] = 1

    plan = solve_integrated_sourcing(payload)
    # Independently enumerate the common purchase and each state's fulfilment.
    best = None
    for buy in range(3):
        if buy * 70 > 200:
            continue
        for high_x in range(3):
            for low_x in range(2):
                if high_x > buy:
                    continue
                if low_x > 1:  # third-party daily supplier capacity
                    continue
                high_npv = 300.0 * high_x - 70.0 * buy
                low_npv = 150.0 * low_x - 70.0 * buy
                expected = 0.5 * high_npv + 0.5 * low_npv
                if best is None or expected > best[0]:
                    best = (expected, buy)
    assert plan.status == "optimal"
    assert plan.expected_npv_toman == pytest.approx(best[0])
    assert plan.segment_decisions[0].recommended_new_purchase_units == best[1]


def test_one_state_result_matches_deterministic_portfolio_model():
    from mepo.economics.portfolio import AssetPortfolioScenario

    deterministic = {
        "scenario_id": "one-state-equivalence",
        "horizon_days": 2,
        "annual_discount_rate": 0.0,
        "capital_budget_toman": 100.0,
        "payment_processor_fee_rate": 0.0,
        "delivery_fee_treatment": "gross_principal",
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic equivalence test.",
        "segments": [{
            "segment_id": "seg-a", "equipment_category": "test", "location_id": "zone-a",
            "initial_owned_units": 0, "max_new_purchase_units": 1,
            "acquisition_cost_per_unit_toman": 100.0, "purchase_lead_days": 0,
            "useful_life_days": 100, "terminal_residual_value_per_new_unit_toman": 0.0,
            "fixed_owned_cost_per_unit_per_day_toman": 0.0,
            "maintenance_unavailable_owned_units_by_day": [0, 0],
            "third_party_capacity_by_day": [1, 1], "commission_rate": 0.15,
        }],
        "demand_cohorts": [
            _cohort("owned-1", "owned_listing", 1, 300.0),
            _cohort("third-1", "third_party_listing", 1, 1000.0),
        ],
    }
    deterministic["demand_cohorts"][0].update({"return_day_exclusive": 2, "asset_release_day_exclusive": 2})
    deterministic["demand_cohorts"][1].update({"return_day_exclusive": 2, "asset_release_day_exclusive": 2})
    old_plan = solve_asset_portfolio(AssetPortfolioScenario.model_validate(deterministic))

    stochastic = {
        "scenario_id": "one-state-equivalence",
        "horizon_days": 2,
        "annual_discount_rate": 0.0,
        "capital_budget_toman": 100.0,
        "payment_processor_fee_rate": 0.0,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic equivalence test.",
        "risk_aversion_weight": 0.0,
        "segments": [{k: v for k, v in deterministic["segments"][0].items() if k != "third_party_capacity_by_day"}],
        "uncertainty_states": [{
            "state_id": "certain", "probability": 1.0,
            "third_party_capacity": [{"segment_id": "seg-a", "available_units_by_day": [1, 1]}],
            "demand_cohorts": deterministic["demand_cohorts"],
        }],
    }
    new_plan = solve_integrated_sourcing(IntegratedSourcingScenario.model_validate(stochastic))
    assert new_plan.status == old_plan.status == "optimal"
    assert new_plan.expected_npv_toman == pytest.approx(old_plan.objective_npv_toman)
    assert new_plan.segment_decisions[0].recommended_new_purchase_units == old_plan.segment_decisions[0].recommended_new_purchase_units


def test_input_and_output_validate_against_exported_json_schemas():
    import json
    from pathlib import Path
    import jsonschema

    root = Path(__file__).resolve().parents[1]
    input_schema = json.loads((root / "schemas/sourcing/integrated_sourcing_scenario.schema.json").read_text())
    output_schema = json.loads((root / "schemas/sourcing/integrated_sourcing_plan.schema.json").read_text())
    payload = tiny_stochastic_scenario()
    jsonschema.validate(payload, input_schema)
    plan = solve_integrated_sourcing(payload)
    jsonschema.validate(plan.to_dict(), output_schema)


def test_csv_scenario_assembler_combines_joint_states_and_capacity(tmp_path):
    import csv
    import json
    from examples.portfolio.assemble_sourcing_scenario import assemble

    def write_csv(name, fields, rows):
        path = tmp_path / name
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader(); writer.writerows(rows)
        return path

    metadata = {
        "scenario_id": "assembled-test", "horizon_days": 2,
        "annual_discount_rate": 0.1, "capital_budget_toman": 100,
        "payment_processor_fee_rate": 0.008, "delivery_fee_treatment": "gross_principal",
        "data_provenance": "synthetic", "data_provenance_note": "CSV assembly test.",
        "risk_aversion_weight": 0.0, "shortfall_target_npv_toman": 0,
        "cvar_confidence_level": 0.95, "scenario_probability_rule": "equal weights",
    }
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    segments_path = write_csv("segments.csv", [
        "segment_id", "equipment_category", "location_id", "initial_owned_units", "max_new_purchase_units",
        "acquisition_cost_per_unit_toman", "purchase_lead_days", "useful_life_days",
        "terminal_residual_value_per_new_unit_toman", "fixed_owned_cost_per_unit_per_day_toman", "commission_rate",
    ], [{
        "segment_id": "seg-a", "equipment_category": "test", "location_id": "zone-a",
        "initial_owned_units": 0, "max_new_purchase_units": 1,
        "acquisition_cost_per_unit_toman": 100, "purchase_lead_days": 0,
        "useful_life_days": 100, "terminal_residual_value_per_new_unit_toman": 0,
        "fixed_owned_cost_per_unit_per_day_toman": 0, "commission_rate": 0.15,
    }])
    maintenance_path = write_csv("maintenance.csv", ["segment_id", "day_index", "maintenance_unavailable_owned_units"], [
        {"segment_id": "seg-a", "day_index": 1, "maintenance_unavailable_owned_units": 0},
        {"segment_id": "seg-a", "day_index": 2, "maintenance_unavailable_owned_units": 0},
    ])
    states_path = write_csv("states.csv", ["state_id", "probability", "state_description", "scenario_generation_method"], [
        {"state_id": "state-a", "probability": 1.0, "state_description": "single state", "scenario_generation_method": "fixed"},
    ])
    capacity_path = write_csv("capacity.csv", ["state_id", "segment_id", "day_index", "available_units"], [
        {"state_id": "state-a", "segment_id": "seg-a", "day_index": 1, "available_units": 1},
        {"state_id": "state-a", "segment_id": "seg-a", "day_index": 2, "available_units": 1},
    ])
    demand_path = write_csv("demand.csv", [
        "state_id", "cohort_id", "segment_id", "channel", "demand_units", "start_day",
        "return_day_exclusive", "asset_release_day_exclusive", "rental_amount_per_unit_toman",
        "delivery_fee_collected_per_unit_toman", "logistics_cost_per_unit_toman",
        "platform_service_cost_per_unit_toman", "expected_risk_cost_per_unit_toman", "minimum_fulfilment_rate",
    ], [{
        "state_id": "state-a", "cohort_id": "demand-1", "segment_id": "seg-a", "channel": "owned_listing",
        "demand_units": 1, "start_day": 1, "return_day_exclusive": 2, "asset_release_day_exclusive": 2,
        "rental_amount_per_unit_toman": 300, "delivery_fee_collected_per_unit_toman": 0,
        "logistics_cost_per_unit_toman": 0, "platform_service_cost_per_unit_toman": 0,
        "expected_risk_cost_per_unit_toman": 0, "minimum_fulfilment_rate": 0,
    }])

    payload = assemble(metadata_path, segments_path, maintenance_path, states_path, capacity_path, demand_path)
    model = IntegratedSourcingScenario.model_validate(payload)
    assert model.uncertainty_states[0].third_party_capacity[0].available_units_by_day == [1, 1]
    assert "single state" in model.data_provenance_note
    assembled_plan = solve_integrated_sourcing(model)
    assert assembled_plan.status == "optimal"
    assert assembled_plan.segment_decisions[0].recommended_new_purchase_units == 1

    metadata["horizon_days"] = True
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match="not Boolean"):
        assemble(metadata_path, segments_path, maintenance_path, states_path, capacity_path, demand_path)
