from __future__ import annotations

from itertools import product

import pytest

from mepo.operations.inventory import InventoryScenario, solve_deterministic_inventory


def _scenario(cohorts, *, initial=1, horizon=4, arrivals=None, returns=None, scenario_id="test"):
    return {
        "scenario_id": scenario_id,
        "equipment_category": "bilirubin_device",
        "location_id": "city_a",
        "horizon_periods": horizon,
        "initial_available_units": initial,
        "exogenous_arrivals_by_period": arrivals or [0] * horizon,
        "exogenous_returns_by_period": returns or [0] * horizon,
        "demand_cohorts": cohorts,
    }


def _oracle(scenario: dict):
    """Independent exhaustive enumeration over integer cohort fulfilment levels."""
    cohorts = scenario["demand_cohorts"]
    best_score = float("-inf")
    best_vectors = []
    for vector in product(*(range(c["demand_units"] + 1) for c in cohorts)):
        stock = scenario["initial_available_units"]
        feasible = True
        score = 0.0
        for t in range(1, scenario["horizon_periods"] + 1):
            stock += scenario["exogenous_arrivals_by_period"][t - 1]
            stock += scenario["exogenous_returns_by_period"][t - 1]
            stock += sum(vector[k] for k, c in enumerate(cohorts) if c["return_period"] == t)
            stock -= sum(vector[k] for k, c in enumerate(cohorts) if c["start_period"] == t)
            if stock < 0:
                feasible = False
                break
        if feasible:
            score = sum(vector[k] * c["priority_weight"] for k, c in enumerate(cohorts))
            if score > best_score + 1e-9:
                best_score = score
                best_vectors = [vector]
            elif abs(score - best_score) <= 1e-9:
                best_vectors.append(vector)
    return best_score, best_vectors


def test_hand_calculated_toy_accepts_a_and_c_not_b():
    scenario = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 3, "priority_weight": 10},
        {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 4, "priority_weight": 1},
        {"cohort_id": "C", "demand_units": 1, "start_period": 3, "return_period": 4, "priority_weight": 2},
    ])
    result = solve_deterministic_inventory(scenario)
    accepted = {row["cohort_id"]: row["accepted_units"] for row in result.to_dict()["accepted_by_cohort"]}
    assert result.status == "optimal"
    assert result.objective_score == pytest.approx(12.0)
    assert accepted == {"A": 1, "B": 0, "C": 1}
    assert [row["closing_available_inventory"] for row in result.to_dict()["inventory_balance"]] == [0, 0, 0, 1]
    assert result.to_dict()["run_metadata"]["optimality_scope"] == "global_milp_optimum_for_deterministic_integer_inventory_balance_model"


def test_returns_are_available_at_beginning_of_exclusive_return_period():
    scenario = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 3, "priority_weight": 1},
        {"cohort_id": "B", "demand_units": 1, "start_period": 3, "return_period": 4, "priority_weight": 1},
    ])
    result = solve_deterministic_inventory(scenario)
    assert [r["accepted_units"] for r in result.to_dict()["accepted_by_cohort"]] == [1, 1]
    p3 = result.to_dict()["inventory_balance"][2]
    assert p3["returns_from_accepted_cohorts"] == 1
    assert p3["accepted_rentals_started"] == 1
    assert p3["closing_available_inventory"] == 0


def test_exogenous_arrivals_and_returns_are_applied_at_period_open():
    scenario = _scenario([
        {"cohort_id": "A", "demand_units": 2, "start_period": 2, "return_period": 4, "priority_weight": 1},
    ], initial=0, arrivals=[0, 1, 0, 0], returns=[0, 1, 0, 0])
    result = solve_deterministic_inventory(scenario)
    assert result.to_dict()["accepted_by_cohort"][0]["accepted_units"] == 2
    p2 = result.to_dict()["inventory_balance"][1]
    assert p2["exogenous_arrivals"] == 1
    assert p2["exogenous_returns"] == 1
    assert p2["accepted_rentals_started"] == 2
    assert p2["closing_available_inventory"] == 0


def test_eight_exhaustive_oracle_instances():
    cases = [
        _scenario([
            {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 3, "priority_weight": 5},
            {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 4, "priority_weight": 2},
        ], scenario_id="oracle-1"),
        _scenario([
            {"cohort_id": "A", "demand_units": 2, "start_period": 1, "return_period": 3, "priority_weight": 3},
            {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 4, "priority_weight": 8},
        ], initial=2, scenario_id="oracle-2"),
        _scenario([
            {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 2, "priority_weight": 1},
            {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 3, "priority_weight": 1},
            {"cohort_id": "C", "demand_units": 1, "start_period": 3, "return_period": 4, "priority_weight": 1},
        ], initial=1, scenario_id="oracle-3"),
        _scenario([
            {"cohort_id": "A", "demand_units": 2, "start_period": 1, "return_period": 4, "priority_weight": 4},
            {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 3, "priority_weight": 10},
        ], initial=2, scenario_id="oracle-4"),
        _scenario([
            {"cohort_id": "A", "demand_units": 1, "start_period": 2, "return_period": 5, "priority_weight": 7},
            {"cohort_id": "B", "demand_units": 1, "start_period": 3, "return_period": 5, "priority_weight": 6},
            {"cohort_id": "C", "demand_units": 1, "start_period": 4, "return_period": 5, "priority_weight": 2},
        ], initial=1, horizon=4, scenario_id="oracle-5"),
        _scenario([
            {"cohort_id": "A", "demand_units": 2, "start_period": 1, "return_period": 2, "priority_weight": 1},
            {"cohort_id": "B", "demand_units": 2, "start_period": 2, "return_period": 3, "priority_weight": 1},
            {"cohort_id": "C", "demand_units": 1, "start_period": 3, "return_period": 5, "priority_weight": 9},
        ], initial=1, horizon=4, scenario_id="oracle-6"),
        _scenario([
            {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 4, "priority_weight": 10},
            {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 3, "priority_weight": 8},
            {"cohort_id": "C", "demand_units": 1, "start_period": 4, "return_period": 5, "priority_weight": 3},
        ], initial=2, scenario_id="oracle-7"),
        _scenario([
            {"cohort_id": "A", "demand_units": 2, "start_period": 1, "return_period": 5, "priority_weight": 2},
            {"cohort_id": "B", "demand_units": 2, "start_period": 3, "return_period": 5, "priority_weight": 5},
        ], initial=2, horizon=4, arrivals=[0, 0, 1, 0], scenario_id="oracle-8"),
    ]
    for scenario in cases:
        oracle_score, _ = _oracle(scenario)
        result = solve_deterministic_inventory(scenario)
        assert result.status == "optimal", scenario["scenario_id"]
        assert result.objective_score == pytest.approx(oracle_score), scenario["scenario_id"]
        # Independently verify every stock-balance transition from the returned plan.
        for row in result.to_dict()["inventory_balance"]:
            assert row["closing_available_inventory"] == (
                row["opening_inventory"] + row["exogenous_arrivals"] + row["exogenous_returns"]
                + row["returns_from_accepted_cohorts"] - row["accepted_rentals_started"]
            )
            assert row["closing_available_inventory"] >= 0


def test_model_rejects_duplicate_cohort_ids():
    data = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 2, "priority_weight": 1},
        {"cohort_id": "A", "demand_units": 1, "start_period": 2, "return_period": 3, "priority_weight": 1},
    ])
    with pytest.raises(ValueError, match="unique"):
        InventoryScenario.model_validate(data)


@pytest.mark.parametrize("bad", [True, 1.0, "1", -1])
def test_demand_units_must_be_strict_nonnegative_integer(bad):
    data = _scenario([
        {"cohort_id": "A", "demand_units": bad, "start_period": 1, "return_period": 2, "priority_weight": 1},
    ])
    with pytest.raises(ValueError):
        InventoryScenario.model_validate(data)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf"), True, 0, -1])
def test_priority_weight_must_be_positive_finite(bad):
    data = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 2, "priority_weight": bad},
    ])
    with pytest.raises(ValueError):
        InventoryScenario.model_validate(data)


def test_cohort_return_period_must_be_after_start_and_within_horizon():
    for start, end in [(2, 2), (3, 6), (0, 2)]:
        data = _scenario([
            {"cohort_id": "A", "demand_units": 1, "start_period": start, "return_period": end, "priority_weight": 1},
        ])
        with pytest.raises(ValueError):
            InventoryScenario.model_validate(data)


def test_input_hash_changes_when_parameter_changes():
    first = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 3, "priority_weight": 1},
    ])
    second = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 3, "priority_weight": 2},
    ])
    a = solve_deterministic_inventory(first)
    b = solve_deterministic_inventory(second)
    assert a.to_dict()["run_metadata"]["input_hash"] != b.to_dict()["run_metadata"]["input_hash"]


def test_empty_demand_returns_all_exogenous_inventory():
    scenario = _scenario([], initial=2, horizon=3, arrivals=[1, 0, 0], returns=[0, 2, 0])
    result = solve_deterministic_inventory(scenario)
    assert result.status == "optimal"
    assert result.objective_score == pytest.approx(0.0)
    assert [r["closing_available_inventory"] for r in result.to_dict()["inventory_balance"]] == [3, 5, 5]


def test_canonical_json_schemas_validate_toy_input_and_result():
    import json
    from pathlib import Path
    from jsonschema import validate

    root = Path(__file__).resolve().parents[1]
    input_schema = json.loads((root / "schemas" / "inventory_scenario.schema.json").read_text())
    output_schema = json.loads((root / "schemas" / "inventory_plan.schema.json").read_text())
    scenario = json.loads((root / "examples" / "inventory" / "toy_scenario.json").read_text())
    result = solve_deterministic_inventory(scenario).to_dict()
    validate(instance=scenario, schema=input_schema)
    validate(instance=result, schema=output_schema)


@pytest.mark.parametrize("bad", [True, 0, -1, float("nan"), float("inf"), "nope"])
def test_time_limit_rejects_invalid_values(bad):
    data = _scenario([])
    with pytest.raises(ValueError, match="time_limit_seconds"):
        solve_deterministic_inventory(data, time_limit_seconds=bad)


@pytest.mark.parametrize("bad", [True, -0.1, float("nan"), float("inf"), "nope"])
def test_mip_gap_rejects_invalid_values(bad):
    data = _scenario([])
    with pytest.raises(ValueError, match="mip_rel_gap"):
        solve_deterministic_inventory(data, mip_rel_gap=bad)


def test_priority_weight_is_required_not_silently_defaulted():
    data = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 2},
    ])
    with pytest.raises(ValueError):
        InventoryScenario.model_validate(data)


def test_result_contract_rejects_broken_period_continuity():
    scenario = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 2, "priority_weight": 1},
    ])
    result = solve_deterministic_inventory(scenario).to_dict()
    result["inventory_balance"][1]["opening_inventory"] += 1
    result["inventory_balance"][1]["closing_available_inventory"] += 1
    with pytest.raises(ValueError, match="opening inventory"):
        from mepo.operations.inventory import InventoryPlan
        InventoryPlan.model_validate(result)


def test_priority_weight_sensitivity_changes_the_optimal_allocation():
    base = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 3, "priority_weight": 10},
        {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 4, "priority_weight": 1},
        {"cohort_id": "C", "demand_units": 1, "start_period": 3, "return_period": 4, "priority_weight": 2},
    ], scenario_id="sensitivity-base")
    high_b = _scenario([
        {"cohort_id": "A", "demand_units": 1, "start_period": 1, "return_period": 3, "priority_weight": 10},
        {"cohort_id": "B", "demand_units": 1, "start_period": 2, "return_period": 4, "priority_weight": 13},
        {"cohort_id": "C", "demand_units": 1, "start_period": 3, "return_period": 4, "priority_weight": 2},
    ], scenario_id="sensitivity-high-b")
    first = solve_deterministic_inventory(base)
    second = solve_deterministic_inventory(high_b)
    first_allocation = {row.cohort_id: row.accepted_units for row in first.accepted_by_cohort}
    second_allocation = {row.cohort_id: row.accepted_units for row in second.accepted_by_cohort}
    assert first_allocation == {"A": 1, "B": 0, "C": 1}
    assert second_allocation == {"A": 0, "B": 1, "C": 0}
    assert first.objective_score == pytest.approx(12.0)
    assert second.objective_score == pytest.approx(13.0)
