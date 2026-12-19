from __future__ import annotations

from copy import deepcopy
from itertools import product
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from mepo.economics.portfolio import (
    AssetPortfolioScenario,
    build_asset_portfolio_sensitivity,
    solve_asset_portfolio,
)

ROOT = Path(__file__).resolve().parents[1]


def tiny_scenario(**updates):
    payload = {
        "scenario_id": "tiny-portfolio",
        "currency": "TOMAN",
        "horizon_days": 3,
        "annual_discount_rate": 0.0,
        "capital_budget_toman": 1000.0,
        "payment_processor_fee_rate": 0.0,
        "delivery_fee_treatment": "gross_principal",
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic unit-test scenario.",
        "segments": [{
            "segment_id": "seg-a",
            "equipment_category": "bilirubin_device",
            "location_id": "central",
            "initial_owned_units": 0,
            "max_new_purchase_units": 1,
            "acquisition_cost_per_unit_toman": 1000.0,
            "purchase_lead_days": 0,
            "useful_life_days": 365,
            "terminal_residual_value_per_new_unit_toman": 400.0,
            "fixed_owned_cost_per_unit_per_day_toman": 10.0,
            "maintenance_unavailable_owned_units_by_day": [0, 0, 0],
            "third_party_capacity_by_day": [1, 1, 1],
            "commission_rate": 0.15,
        }],
        "demand_cohorts": [{
            "cohort_id": "owned-1",
            "segment_id": "seg-a",
            "channel": "owned_listing",
            "demand_units": 1,
            "start_day": 1,
            "return_day_exclusive": 2,
            "asset_release_day_exclusive": 2,
            "rental_amount_per_unit_toman": 2000.0,
            "delivery_fee_collected_per_unit_toman": 0.0,
            "logistics_cost_per_unit_toman": 0.0,
            "platform_service_cost_per_unit_toman": 0.0,
            "expected_risk_cost_per_unit_toman": 0.0,
            "minimum_fulfilment_rate": 0.0,
        }],
    }
    for key, value in updates.items():
        payload[key] = value
    return payload


def test_hand_calculated_asset_purchase_npv():
    plan = solve_asset_portfolio(tiny_scenario())
    assert plan.status == "optimal"
    assert plan.segment_decisions[0].recommended_new_purchase_units == 1
    # 2,000 rental cash contribution - 1,000 acquisition - 30 fixed carrying + 400 salvage.
    assert plan.objective_npv_toman == pytest.approx(1370.0)
    assert plan.financial_summary.baseline_npv_no_new_purchase_toman == pytest.approx(0.0)
    assert plan.financial_summary.incremental_npv_from_new_purchases_toman == pytest.approx(1370.0)


def test_unprofitable_owned_purchase_is_not_selected():
    payload = tiny_scenario()
    payload["demand_cohorts"][0]["rental_amount_per_unit_toman"] = 300.0
    plan = solve_asset_portfolio(payload)
    assert plan.status == "optimal"
    assert plan.segment_decisions[0].recommended_new_purchase_units == 0
    assert plan.financial_summary.incremental_npv_from_new_purchases_toman == pytest.approx(0.0)
    assert plan.cohort_allocations[0].accepted_units == 0
    assert plan.cohort_allocations[0].unmet_units == 1


def test_purchase_capex_budget_is_respected():
    payload = tiny_scenario(capital_budget_toman=999.0)
    plan = solve_asset_portfolio(payload)
    assert plan.segment_decisions[0].recommended_new_purchase_units == 0
    assert plan.financial_summary.acquisition_capex_toman == 0


def test_procurement_lead_time_prevents_using_asset_too_early():
    payload = tiny_scenario()
    payload["segments"][0]["purchase_lead_days"] = 2
    payload["demand_cohorts"][0]["start_day"] = 1
    payload["demand_cohorts"][0]["return_day_exclusive"] = 2
    payload["demand_cohorts"][0]["asset_release_day_exclusive"] = 2
    plan = solve_asset_portfolio(payload)
    assert plan.segment_decisions[0].recommended_new_purchase_units == 0
    assert plan.cohort_allocations[0].accepted_units == 0


def test_owned_and_third_party_listing_demand_are_not_substituted():
    payload = tiny_scenario()
    payload["segments"][0]["initial_owned_units"] = 0
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["demand_cohorts"].append({
        "cohort_id": "third-party-1", "segment_id": "seg-a",
        "channel": "third_party_listing", "demand_units": 1,
        "start_day": 1, "return_day_exclusive": 2,
            "asset_release_day_exclusive": 2,
        "rental_amount_per_unit_toman": 1000.0,
        "delivery_fee_collected_per_unit_toman": 100.0,
        "logistics_cost_per_unit_toman": 20.0,
        "platform_service_cost_per_unit_toman": 10.0,
        "expected_risk_cost_per_unit_toman": 0.0,
    })
    plan = solve_asset_portfolio(payload)
    result = {x.cohort_id: x for x in plan.cohort_allocations}
    assert result["owned-1"].accepted_units == 0
    assert result["third-party-1"].accepted_units == 1
    assert result["owned-1"].unmet_units == 1


def test_third_party_contribution_uses_commission_not_owner_gmv():
    payload = tiny_scenario()
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["payment_processor_fee_rate"] = 0.008
    payload["demand_cohorts"] = [{
        "cohort_id": "third-party-1", "segment_id": "seg-a",
        "channel": "third_party_listing", "demand_units": 1,
        "start_day": 1, "return_day_exclusive": 2,
            "asset_release_day_exclusive": 2,
        "rental_amount_per_unit_toman": 1000.0,
        "delivery_fee_collected_per_unit_toman": 100.0,
        "logistics_cost_per_unit_toman": 20.0,
        "platform_service_cost_per_unit_toman": 10.0,
        "expected_risk_cost_per_unit_toman": 5.0,
    }]
    plan = solve_asset_portfolio(payload)
    fs = plan.financial_summary
    # 15% commission + 100 delivery fee - 20 logistics - 8 payment - 10 support - 5 risk.
    assert fs.third_party_rental_gmv_toman == pytest.approx(1000)
    assert fs.third_party_commission_revenue_toman == pytest.approx(150)
    assert fs.third_party_supplier_remittance_toman == pytest.approx(850)
    assert fs.payment_processor_cost_toman == pytest.approx(8.8)
    assert fs.undiscounted_rental_transaction_contribution_before_fixed_asset_costs_and_capex_toman == pytest.approx(206.2)


def test_delivery_fee_accounting_presentation_does_not_change_management_cash_npv():
    gross_payload = tiny_scenario(delivery_fee_treatment="gross_principal")
    net_payload = tiny_scenario(delivery_fee_treatment="net_pass_through")
    gross_payload["demand_cohorts"][0]["delivery_fee_collected_per_unit_toman"] = 100.0
    net_payload["demand_cohorts"][0]["delivery_fee_collected_per_unit_toman"] = 100.0
    gross = solve_asset_portfolio(gross_payload)
    net = solve_asset_portfolio(net_payload)
    assert gross.objective_npv_toman == pytest.approx(net.objective_npv_toman)
    assert gross.financial_summary.delivery_fee_reported_revenue_toman == pytest.approx(100.0)
    assert net.financial_summary.delivery_fee_reported_revenue_toman == pytest.approx(0.0)
    assert net.financial_summary.delivery_fee_net_pass_through_result_toman == pytest.approx(100.0)


def test_channel_price_is_exogenous_and_input_is_not_mutated():
    payload = tiny_scenario()
    before = deepcopy(payload)
    solve_asset_portfolio(payload)
    assert payload == before


def test_minimum_fulfilment_rate_is_enforced():
    payload = tiny_scenario()
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["demand_cohorts"][0]["minimum_fulfilment_rate"] = 1.0
    plan = solve_asset_portfolio(payload)
    assert plan.status == "infeasible"
    assert plan.objective_npv_toman is None


def test_maintenance_capacity_block_reduces_usable_owned_supply():
    payload = tiny_scenario()
    payload["segments"][0]["initial_owned_units"] = 1
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["segments"][0]["maintenance_unavailable_owned_units_by_day"] = [1, 0, 0]
    plan = solve_asset_portfolio(payload)
    assert plan.cohort_allocations[0].accepted_units == 0
    assert plan.day_balances[0].usable_owned_capacity == 0


def test_baseline_and_purchase_increment_are_reconciled():
    plan = solve_asset_portfolio(tiny_scenario())
    fs = plan.financial_summary
    assert fs.optimized_npv_toman == pytest.approx(plan.objective_npv_toman)
    assert fs.incremental_npv_from_new_purchases_toman == pytest.approx(
        fs.optimized_npv_toman - fs.baseline_npv_no_new_purchase_toman
    )
    assert fs.incremental_npv_from_new_purchases_toman >= -1e-6


def test_invalid_finite_sign_and_duration_inputs_are_rejected():
    base = tiny_scenario()
    bad = deepcopy(base); bad["segments"][0]["acquisition_cost_per_unit_toman"] = float("nan")
    with pytest.raises(ValidationError): AssetPortfolioScenario.model_validate(bad)
    bad = deepcopy(base); bad["segments"][0]["fixed_owned_cost_per_unit_per_day_toman"] = -1
    with pytest.raises(ValidationError): AssetPortfolioScenario.model_validate(bad)
    bad = deepcopy(base); bad["demand_cohorts"][0]["return_day_exclusive"] = 1
    with pytest.raises(ValidationError): AssetPortfolioScenario.model_validate(bad)
    bad = deepcopy(base); bad["demand_cohorts"][0]["demand_units"] = True
    with pytest.raises(ValidationError): AssetPortfolioScenario.model_validate(bad)
    bad = deepcopy(base); bad["segments"][0]["maintenance_unavailable_owned_units_by_day"] = [0, 0]
    with pytest.raises(ValidationError): AssetPortfolioScenario.model_validate(bad)


def test_terminal_residual_cannot_exceed_acquisition_cost():
    bad = tiny_scenario()
    bad["segments"][0]["terminal_residual_value_per_new_unit_toman"] = 1001
    with pytest.raises(ValidationError, match="cannot exceed acquisition"):
        AssetPortfolioScenario.model_validate(bad)


def test_metadata_includes_hashes_scope_and_assumptions():
    plan = solve_asset_portfolio(tiny_scenario())
    metadata = plan.run_metadata
    assert len(metadata.input_hash) == 64
    assert len(metadata.config_hash) == 64
    assert "fixed_listing_channel_demand" in metadata.optimality_scope
    assert metadata.solver_name == "scipy.optimize.milp/HiGHS"
    assert metadata.solver_version


def test_toy_scenario_selects_only_profitable_incremental_equipment():
    path = ROOT / "examples" / "portfolio" / "toy_portfolio_scenario.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    plan = solve_asset_portfolio(payload)
    decisions = {row.segment_id: row for row in plan.segment_decisions}
    assert plan.status == "optimal"
    assert decisions["bilirubin_central"].recommended_new_purchase_units == 1
    assert decisions["hospital_bed_central"].recommended_new_purchase_units == 0
    assert plan.financial_summary.incremental_npv_from_new_purchases_toman > 0


def test_sensitivity_runs_are_isolated_and_do_not_mutate_base_scenario():
    payload = tiny_scenario()
    before = deepcopy(payload)
    results = build_asset_portfolio_sensitivity(
        payload, demand_multipliers=[0.5, 1.0, 1.5], acquisition_cost_multipliers=[0.8, 1.0, 1.2]
    )
    assert payload == before
    demand_one = next(r for r in results if r["dimension"] == "demand" and r["input_value"] == 1.0)
    base_plan = solve_asset_portfolio(payload)
    assert demand_one["objective_npv_toman"] == pytest.approx(base_plan.objective_npv_toman)
    assert len({r["input_hash"] for r in results}) == len(results)


def test_default_commission_sensitivity_preserves_segment_specific_base_rates():
    payload = tiny_scenario()
    second_segment = deepcopy(payload["segments"][0])
    second_segment.update({
        "segment_id": "seg-b",
        "equipment_category": "hospital_bed",
        "initial_owned_units": 0,
        "max_new_purchase_units": 0,
        "acquisition_cost_per_unit_toman": 0.0,
        "terminal_residual_value_per_new_unit_toman": 0.0,
        "fixed_owned_cost_per_unit_per_day_toman": 0.0,
        "commission_rate": 0.30,
        "third_party_capacity_by_day": [1, 1, 1],
    })
    payload["segments"].append(second_segment)
    payload["demand_cohorts"].append({
        "cohort_id": "third-party-seg-b",
        "segment_id": "seg-b",
        "channel": "third_party_listing",
        "demand_units": 1,
        "start_day": 1,
        "return_day_exclusive": 2,
        "asset_release_day_exclusive": 2,
        "rental_amount_per_unit_toman": 1000.0,
        "delivery_fee_collected_per_unit_toman": 0.0,
        "logistics_cost_per_unit_toman": 0.0,
        "platform_service_cost_per_unit_toman": 0.0,
        "expected_risk_cost_per_unit_toman": 0.0,
    })

    base_plan = solve_asset_portfolio(payload)
    results = build_asset_portfolio_sensitivity(
        payload,
        demand_multipliers=[1.0],
        acquisition_cost_multipliers=[1.0],
        third_party_price_multipliers=[1.0],
        logistics_cost_multipliers=[1.0],
        annual_discount_rate_values=[0.0],
    )
    commission_base = next(row for row in results if row["dimension"] == "commission_rate")

    assert commission_base["input_value"] is None
    assert commission_base["input_value_type"] == "segment_specific_base_rates"
    assert commission_base["commission_rates_by_segment"] == {"seg-a": 0.15, "seg-b": 0.30}
    assert commission_base["objective_npv_toman"] == pytest.approx(base_plan.objective_npv_toman)


def test_multi_segment_global_capital_budget_matches_hand_calculated_optimum():
    payload = tiny_scenario(horizon_days=2, capital_budget_toman=50.0)
    segment_a = deepcopy(payload["segments"][0])
    segment_a.update({
        "segment_id": "bilirubin",
        "equipment_category": "bilirubin_device",
        "max_new_purchase_units": 1,
        "acquisition_cost_per_unit_toman": 50.0,
        "terminal_residual_value_per_new_unit_toman": 20.0,
        "fixed_owned_cost_per_unit_per_day_toman": 0.0,
        "maintenance_unavailable_owned_units_by_day": [0, 0],
        "third_party_capacity_by_day": [0, 0],
    })
    segment_b = deepcopy(segment_a)
    segment_b.update({
        "segment_id": "hospital_bed",
        "equipment_category": "hospital_bed",
    })
    payload["segments"] = [segment_a, segment_b]
    payload["demand_cohorts"] = [
        {
            "cohort_id": "owned-bilirubin", "segment_id": "bilirubin", "channel": "owned_listing",
            "demand_units": 1, "start_day": 1, "return_day_exclusive": 2,
            "asset_release_day_exclusive": 2, "rental_amount_per_unit_toman": 100.0,
            "delivery_fee_collected_per_unit_toman": 0.0, "logistics_cost_per_unit_toman": 0.0,
            "platform_service_cost_per_unit_toman": 0.0, "expected_risk_cost_per_unit_toman": 0.0,
        },
        {
            "cohort_id": "owned-bed", "segment_id": "hospital_bed", "channel": "owned_listing",
            "demand_units": 1, "start_day": 1, "return_day_exclusive": 2,
            "asset_release_day_exclusive": 2, "rental_amount_per_unit_toman": 200.0,
            "delivery_fee_collected_per_unit_toman": 0.0, "logistics_cost_per_unit_toman": 0.0,
            "platform_service_cost_per_unit_toman": 0.0, "expected_risk_cost_per_unit_toman": 0.0,
        },
    ]
    plan = solve_asset_portfolio(payload)
    decisions = {row.segment_id: row for row in plan.segment_decisions}
    assert plan.status == "optimal"
    assert decisions["bilirubin"].recommended_new_purchase_units == 0
    assert decisions["hospital_bed"].recommended_new_purchase_units == 1
    assert plan.financial_summary.incremental_npv_from_new_purchases_toman == pytest.approx(170.0)


def test_owned_purchase_does_not_create_or_substitute_third_party_capacity():
    payload = tiny_scenario(horizon_days=2)
    payload["segments"][0]["initial_owned_units"] = 0
    payload["segments"][0]["max_new_purchase_units"] = 1
    payload["segments"][0]["third_party_capacity_by_day"] = [1, 1]
    payload["segments"][0]["maintenance_unavailable_owned_units_by_day"] = [0, 0]
    payload["demand_cohorts"] = [{
        "cohort_id": "already-selected-third-party-listing", "segment_id": "seg-a",
        "channel": "third_party_listing", "demand_units": 1,
        "start_day": 1, "return_day_exclusive": 2, "asset_release_day_exclusive": 2,
        "rental_amount_per_unit_toman": 1000.0, "delivery_fee_collected_per_unit_toman": 0.0,
        "logistics_cost_per_unit_toman": 0.0, "platform_service_cost_per_unit_toman": 0.0,
        "expected_risk_cost_per_unit_toman": 0.0,
    }]
    plan = solve_asset_portfolio(payload)
    assert plan.cohort_allocations[0].accepted_units == 1
    assert plan.segment_decisions[0].recommended_new_purchase_units == 0


def test_explicit_commission_rate_sensitivity_is_a_global_uniform_shock():
    payload = tiny_scenario()
    second_segment = deepcopy(payload["segments"][0])
    second_segment.update({
        "segment_id": "seg-b",
        "equipment_category": "hospital_bed",
        "initial_owned_units": 0,
        "max_new_purchase_units": 0,
        "acquisition_cost_per_unit_toman": 0.0,
        "terminal_residual_value_per_new_unit_toman": 0.0,
        "fixed_owned_cost_per_unit_per_day_toman": 0.0,
        "commission_rate": 0.30,
        "third_party_capacity_by_day": [1, 1, 1],
    })
    payload["segments"].append(second_segment)
    results = build_asset_portfolio_sensitivity(
        payload,
        demand_multipliers=[1.0],
        acquisition_cost_multipliers=[1.0],
        third_party_price_multipliers=[1.0],
        logistics_cost_multipliers=[1.0],
        commission_rate_values=[0.20],
        annual_discount_rate_values=[0.0],
    )
    row = next(item for item in results if item["dimension"] == "commission_rate")
    assert row["input_value_type"] == "absolute_rate"
    assert row["commission_rates_by_segment"] == {"seg-a": 0.20, "seg-b": 0.20}


def _brute_force_npv(payload, buy_units, accepted_units):
    """Independent tiny-instance enumerator; intentionally does not call model helpers."""
    horizon = payload["horizon_days"]
    rate = payload["annual_discount_rate"]
    payment_rate = payload["payment_processor_fee_rate"]
    segment = payload["segments"][0]
    npv = 0.0
    # Rental/commission contributions and channel-specific capacity.
    for cohort, units in zip(payload["demand_cohorts"], accepted_units):
        rent = cohort["rental_amount_per_unit_toman"]
        delivery = cohort["delivery_fee_collected_per_unit_toman"]
        payment = payment_rate * (rent + delivery)
        if cohort["channel"] == "owned_listing":
            rent_platform = rent
        else:
            rent_platform = segment["commission_rate"] * rent
        margin = (rent_platform + delivery - cohort["logistics_cost_per_unit_toman"]
                  - payment - cohort["platform_service_cost_per_unit_toman"]
                  - cohort["expected_risk_cost_per_unit_toman"])
        disc = 1 / ((1 + rate) ** ((cohort["start_day"] - 1) / 365))
        npv += units * margin * disc

    for day in range(1, horizon + 1):
        disc = 1 / ((1 + rate) ** ((day - 1) / 365))
        npv -= segment["initial_owned_units"] * segment["fixed_owned_cost_per_unit_per_day_toman"] * disc
        if day > segment["purchase_lead_days"]:
            npv -= buy_units * segment["fixed_owned_cost_per_unit_per_day_toman"] * disc
    npv -= buy_units * segment["acquisition_cost_per_unit_toman"]
    npv += buy_units * segment["terminal_residual_value_per_new_unit_toman"] / ((1 + rate) ** (horizon / 365))
    return npv


def _enumerate_optimum(payload):
    segment = payload["segments"][0]
    cohorts = payload["demand_cohorts"]
    best = None
    for buy in range(segment["max_new_purchase_units"] + 1):
        if buy * segment["acquisition_cost_per_unit_toman"] > payload["capital_budget_toman"] + 1e-9:
            continue
        for accepted in product(*(range(c["demand_units"] + 1) for c in cohorts)):
            feasible = True
            for day in range(1, payload["horizon_days"] + 1):
                owned_active = sum(
                    accepted[i] for i, c in enumerate(cohorts)
                    if c["channel"] == "owned_listing" and c["start_day"] <= day < c["asset_release_day_exclusive"]
                )
                third_active = sum(
                    accepted[i] for i, c in enumerate(cohorts)
                    if c["channel"] == "third_party_listing" and c["start_day"] <= day < c["asset_release_day_exclusive"]
                )
                fleet = segment["initial_owned_units"] + (buy if day > segment["purchase_lead_days"] else 0)
                usable = fleet - segment["maintenance_unavailable_owned_units_by_day"][day - 1]
                if owned_active > usable or third_active > segment["third_party_capacity_by_day"][day - 1]:
                    feasible = False; break
            if not feasible:
                continue
            for i, c in enumerate(cohorts):
                minimum = int(__import__("math").ceil(c.get("minimum_fulfilment_rate", 0) * c["demand_units"] - 1e-12))
                if accepted[i] < minimum:
                    feasible = False; break
            if not feasible:
                continue
            value = _brute_force_npv(payload, buy, accepted)
            if best is None or value > best[0] + 1e-7:
                best = (value, buy, accepted)
    return best


@pytest.mark.parametrize("seed", range(8))
def test_eight_independent_exhaustive_oracle_instances(seed):
    # Deterministic varied tiny instances with owned and marketplace cohorts.
    horizon = 4
    base = tiny_scenario(horizon_days=horizon)
    seg = base["segments"][0]
    seg["initial_owned_units"] = seed % 2
    seg["max_new_purchase_units"] = 2
    seg["acquisition_cost_per_unit_toman"] = 500 + seed * 100
    seg["terminal_residual_value_per_new_unit_toman"] = 100 + seed * 25
    seg["fixed_owned_cost_per_unit_per_day_toman"] = 1 + seed
    seg["purchase_lead_days"] = seed % 2
    seg["useful_life_days"] = 365
    seg["maintenance_unavailable_owned_units_by_day"] = [0] * horizon
    seg["third_party_capacity_by_day"] = [1 + (seed % 2)] * horizon
    base["capital_budget_toman"] = 1800 + seed * 250
    base["annual_discount_rate"] = seed * 0.03
    base["demand_cohorts"] = [
        {
            "cohort_id": "O1", "segment_id": "seg-a", "channel": "owned_listing",
            "demand_units": 1 + (seed % 2), "start_day": 1, "return_day_exclusive": 3,
            "asset_release_day_exclusive": 3,
            "rental_amount_per_unit_toman": 900 + seed * 70,
            "delivery_fee_collected_per_unit_toman": 30,
            "logistics_cost_per_unit_toman": 50,
            "platform_service_cost_per_unit_toman": 20,
            "expected_risk_cost_per_unit_toman": 5,
        },
        {
            "cohort_id": "T1", "segment_id": "seg-a", "channel": "third_party_listing",
            "demand_units": 1, "start_day": 2, "return_day_exclusive": 4,
            "asset_release_day_exclusive": 4,
            "rental_amount_per_unit_toman": 700 + seed * 40,
            "delivery_fee_collected_per_unit_toman": 30,
            "logistics_cost_per_unit_toman": 50,
            "platform_service_cost_per_unit_toman": 10,
            "expected_risk_cost_per_unit_toman": 5,
        },
    ]
    scenario = AssetPortfolioScenario.model_validate(base)
    oracle = _enumerate_optimum(base)
    plan = solve_asset_portfolio(scenario)
    assert plan.status == "optimal"
    assert oracle is not None
    assert plan.objective_npv_toman == pytest.approx(oracle[0], abs=1e-5)
    assert plan.segment_decisions[0].recommended_new_purchase_units == oracle[1]


def test_cashflow_event_ledger_reconciles_exactly_to_reported_npv():
    plan = solve_asset_portfolio(tiny_scenario())
    assert sum(e.discounted_net_cash_flow_toman for e in plan.cashflow_events) == pytest.approx(
        plan.objective_npv_toman, abs=1e-6
    )
    assert plan.cashflow_events[0].timing == "time_zero"
    assert plan.cashflow_events[-1].timing == "horizon_end"


def test_third_party_gross_collection_less_supplier_remittance_equals_commission():
    payload = tiny_scenario()
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["payment_processor_fee_rate"] = 0.0
    payload["demand_cohorts"] = [{
        "cohort_id": "third-party-cashflow", "segment_id": "seg-a",
        "channel": "third_party_listing", "demand_units": 1,
        "start_day": 1, "return_day_exclusive": 2,
            "asset_release_day_exclusive": 2,
        "rental_amount_per_unit_toman": 1000.0,
        "delivery_fee_collected_per_unit_toman": 0.0,
        "logistics_cost_per_unit_toman": 0.0,
        "platform_service_cost_per_unit_toman": 0.0,
        "expected_risk_cost_per_unit_toman": 0.0,
    }]
    plan = solve_asset_portfolio(payload)
    day = next(e for e in plan.cashflow_events if e.event_id == "OPERATING_DAY_0001")
    assert day.third_party_rental_cash_collected_toman == pytest.approx(1000)
    assert day.third_party_supplier_remittance_toman == pytest.approx(850)
    assert day.third_party_commission_revenue_toman == pytest.approx(150)
    assert day.third_party_rental_cash_collected_toman - day.third_party_supplier_remittance_toman == pytest.approx(
        day.third_party_commission_revenue_toman
    )


def test_post_return_cleaning_buffer_consumes_capacity_until_asset_release():
    payload = tiny_scenario()
    payload["segments"][0]["initial_owned_units"] = 1
    payload["segments"][0]["max_new_purchase_units"] = 0
    payload["demand_cohorts"] = [
        {
            "cohort_id": "first", "segment_id": "seg-a", "channel": "owned_listing",
            "demand_units": 1, "start_day": 1, "return_day_exclusive": 2,
            "asset_release_day_exclusive": 4,
            "rental_amount_per_unit_toman": 1000,
            "delivery_fee_collected_per_unit_toman": 0,
            "logistics_cost_per_unit_toman": 0,
            "platform_service_cost_per_unit_toman": 0,
            "expected_risk_cost_per_unit_toman": 0,
        },
        {
            "cohort_id": "second", "segment_id": "seg-a", "channel": "owned_listing",
            "demand_units": 1, "start_day": 3, "return_day_exclusive": 4,
            "asset_release_day_exclusive": 4,
            "rental_amount_per_unit_toman": 1000,
            "delivery_fee_collected_per_unit_toman": 0,
            "logistics_cost_per_unit_toman": 0,
            "platform_service_cost_per_unit_toman": 0,
            "expected_risk_cost_per_unit_toman": 0,
        },
    ]
    plan = solve_asset_portfolio(payload)
    results = {r.cohort_id: r for r in plan.cohort_allocations}
    assert results["first"].accepted_units == 1
    assert results["second"].accepted_units == 0
    payload["demand_cohorts"][0]["asset_release_day_exclusive"] = 2
    no_buffer_plan = solve_asset_portfolio(payload)
    no_buffer = {r.cohort_id: r for r in no_buffer_plan.cohort_allocations}
    assert no_buffer["second"].accepted_units == 1


def test_segment_npv_decomposition_sums_to_portfolio_npv():
    payload = json.loads((ROOT / "examples" / "portfolio" / "toy_portfolio_scenario.json").read_text())
    plan = solve_asset_portfolio(payload)
    assert sum(row.optimized_segment_npv_toman for row in plan.segment_decisions) == pytest.approx(
        plan.objective_npv_toman, abs=1e-5
    )
    assert sum(row.incremental_npv_due_to_purchase_toman for row in plan.segment_decisions) == pytest.approx(
        plan.financial_summary.incremental_npv_from_new_purchases_toman, abs=1e-5
    )


def test_half_demand_sensitivity_uses_half_up_integer_rounding():
    payload = tiny_scenario()
    payload["demand_cohorts"][0]["demand_units"] = 1
    results = build_asset_portfolio_sensitivity(payload, demand_multipliers=[0.5])
    result = results[0]
    # One half of an indivisible rental is rounded half-up to one unit; the
    # sensitivity must not silently erase the cohort via Python's bankers' rounding.
    assert result["status"] == "optimal"
    assert result["new_purchase_units"] in {0, 1}
    assert result["total_demand_units"] == 1
    assert result["input_value_type"] == "multiplier"


def test_portfolio_input_and_output_validate_against_exported_json_schemas():
    jsonschema = pytest.importorskip("jsonschema")
    scenario_schema = json.loads((ROOT / "schemas/portfolio/asset_portfolio_scenario.schema.json").read_text())
    result_schema = json.loads((ROOT / "schemas/portfolio/asset_portfolio_plan.schema.json").read_text())
    payload = tiny_scenario()
    jsonschema.validate(payload, scenario_schema)
    plan = solve_asset_portfolio(payload)
    jsonschema.validate(plan.to_dict(), result_schema)


def test_npv_basis_and_cash_timing_convention_are_explicit_in_result():
    plan = solve_asset_portfolio(tiny_scenario())
    financial = plan.financial_summary
    assert financial.npv_basis == "pre_tax_unlevered_nominal_cashflow_before_working_capital"
    assert financial.cashflow_timing_convention.startswith("transaction_cashflows_at_cohort_start")
    assert any("no inflation or price/cost escalation" in x for x in plan.run_metadata.assumptions)
    assert any("working capital" in x for x in plan.run_metadata.limitations)
