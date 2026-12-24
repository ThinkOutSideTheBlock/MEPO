from __future__ import annotations

import pytest

from examples.operations.build_toy_integrated_operations import build_scenario
from mepo.operations.multilocation_risk import (
    MultiLocationServiceScenario,
    ServiceReturnAvailability,
    evaluate_multilocation_service_scenarios,
)


def test_existing_multilocation_solver_runs_under_external_service_availability_scenarios():
    base = build_scenario()
    existing_asset = next(row for row in base.assets if not row.purchase_candidate)
    report = evaluate_multilocation_service_scenarios(
        base,
        [
            MultiLocationServiceScenario(
                scenario_id="available",
                probability=0.7,
                asset_availability=[],
            ),
            MultiLocationServiceScenario(
                scenario_id="returns-period-2",
                probability=0.3,
                asset_availability=[
                    ServiceReturnAvailability(
                        asset_id=existing_asset.asset_id,
                        available_from_period=2,
                    )
                ],
            ),
        ],
    )
    assert report.scenario_count == 2
    assert report.probability_mass == pytest.approx(1.0)
    assert report.probability_mass_feasible == pytest.approx(1.0)
    assert {row.status for row in report.scenario_results} == {"optimal"}
    assert "perfect information" in " ".join(report.warnings)
    assert all(row.plan.scenario_id.startswith(base.scenario_id) for row in report.scenario_results)


def test_duplicate_service_availability_asset_is_rejected():
    base = build_scenario()
    asset_id = next(row.asset_id for row in base.assets if not row.purchase_candidate)
    scenario = MultiLocationServiceScenario(
        scenario_id="duplicate",
        probability=1,
        asset_availability=[
            ServiceReturnAvailability(asset_id=asset_id, available_from_period=2),
            ServiceReturnAvailability(asset_id=asset_id, available_from_period=3),
        ],
    )
    with pytest.raises(ValueError, match="duplicate asset availability"):
        evaluate_multilocation_service_scenarios(base, [scenario])


def test_unknown_asset_reference_is_rejected():
    base = build_scenario()
    scenario = MultiLocationServiceScenario(
        scenario_id="unknown",
        probability=1,
        asset_availability=[
            ServiceReturnAvailability(asset_id="DOES-NOT-EXIST", available_from_period=2),
        ],
    )
    with pytest.raises(ValueError, match="unknown asset IDs"):
        evaluate_multilocation_service_scenarios(base, [scenario])


def test_external_return_offset_uses_existing_solver_period_length(monkeypatch):
    import mepo.operations.multilocation_risk as module

    base = build_scenario()
    asset = next(row for row in base.assets if not row.purchase_candidate)
    original = module.solve_integrated_operations
    observed = {}

    def capture_scenario(scenario):
        observed["availability"] = next(
            row.available_from_min for row in scenario.assets if row.asset_id == asset.asset_id
        )
        return original(scenario)

    monkeypatch.setattr(module, "solve_integrated_operations", capture_scenario)
    report = module.evaluate_multilocation_service_scenarios(
        base,
        [MultiLocationServiceScenario(
            scenario_id="twelve-hour-period",
            probability=1.0,
            asset_availability=[ServiceReturnAvailability(asset_id=asset.asset_id, available_from_period=2)],
        )],
    )

    assert observed["availability"] == pytest.approx(base.period_hours * 60.0)
    assert report.scenario_results[0].status in {"optimal", "feasible_limit"}
