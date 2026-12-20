from __future__ import annotations

import itertools

import pytest
from pydantic import ValidationError

from mepo.operations.rebalancing import (
    GeographicRebalancingScenario,
    RebalancingLane,
    ZonePeriodDemand,
    solve_geographic_rebalancing,
)


def _scenario(**overrides):
    payload = {
        "scenario_id": "two-zone-test",
        "equipment_category": "oxygen_concentrator",
        "horizon_periods": 2,
        "period_hours": 24,
        "initial_inventory_by_zone": {"A": 2, "B": 0},
        "lanes": [{
            "lane_id": "A-B", "origin_zone_id": "A", "destination_zone_id": "B",
            "travel_time_hours": 24, "cost_per_unit_toman": 10,
            "max_units_per_period": 1,
        }],
        "demand": [
            {"zone_id": "A", "period": 1, "demand_units": 0, "unmet_penalty_per_unit_toman": 100},
            {"zone_id": "A", "period": 2, "demand_units": 0, "unmet_penalty_per_unit_toman": 100},
            {"zone_id": "B", "period": 1, "demand_units": 0, "unmet_penalty_per_unit_toman": 100},
            {"zone_id": "B", "period": 2, "demand_units": 1, "unmet_penalty_per_unit_toman": 100},
        ],
    }
    payload.update(overrides)
    return GeographicRebalancingScenario.model_validate(payload)


def test_rebalancing_moves_asset_before_demand_period_and_serves_demand():
    plan = solve_geographic_rebalancing(_scenario())
    assert plan.status == "optimal"
    assert plan.total_unmet_units == 0
    assert plan.total_transfer_cost_toman == 10
    assert len(plan.transfer_decisions) == 1
    decision = plan.transfer_decisions[0]
    assert (decision.departure_period, decision.arrival_period, decision.units) == (1, 2, 1)
    b_period_2 = next(x for x in plan.inventory_balances if x.zone_id == "B" and x.period == 2)
    assert (b_period_2.inbound_units, b_period_2.served_demand_units, b_period_2.closing_inventory) == (1, 1, 0)


def test_transfer_arriving_after_demand_cannot_serve_it():
    payload = _scenario().model_dump(mode="json")
    payload["demand"][-1]["period"] = 1
    payload["demand"][-2]["period"] = 2
    payload["lanes"][0]["travel_time_hours"] = 30
    plan = solve_geographic_rebalancing(payload)
    assert plan.total_unmet_units == 1
    assert not plan.transfer_decisions


def test_inventory_cannot_be_both_served_locally_and_transferred():
    payload = _scenario().model_dump(mode="json")
    payload["demand"][0]["demand_units"] = 2
    payload["demand"][-1]["demand_units"] = 1
    plan = solve_geographic_rebalancing(payload)
    assert plan.total_unmet_units == 1
    assert plan.total_transfer_cost_toman == 0


def test_lane_period_capacity_is_respected():
    payload = _scenario().model_dump(mode="json")
    payload["demand"][-1]["demand_units"] = 2
    plan = solve_geographic_rebalancing(payload)
    assert plan.total_unmet_units == 1
    assert sum(x.units for x in plan.transfer_decisions if x.departure_period == 1) <= 1


def test_holding_cost_is_included_in_objective_and_reconciles():
    payload = _scenario().model_dump(mode="json")
    payload["demand"][-1]["demand_units"] = 0
    payload["holding_cost_per_unit_period_toman"] = 2
    plan = solve_geographic_rebalancing(payload)
    assert plan.total_holding_cost_toman > 0
    assert plan.objective_cost_toman == pytest.approx(
        plan.total_transfer_cost_toman + plan.total_unmet_penalty_toman + plan.total_holding_cost_toman
    )


def test_scenario_requires_one_explicit_equipment_category():
    payload = _scenario().model_dump(mode="json")
    payload.pop("equipment_category")
    with pytest.raises(ValidationError):
        GeographicRebalancingScenario.model_validate(payload)


def test_demand_coverage_must_explicitly_include_zero_zone_periods():
    payload = _scenario().model_dump(mode="json")
    payload["demand"] = payload["demand"][:-1]
    with pytest.raises(ValidationError, match="every zone-period"):
        GeographicRebalancingScenario.model_validate(payload)


def test_lane_travel_and_capacity_contracts_reject_invalid_values():
    with pytest.raises(ValidationError):
        RebalancingLane(
            lane_id="bad", origin_zone_id="A", destination_zone_id="A",
            travel_time_hours=1, cost_per_unit_toman=0, max_units_per_period=1,
        )


def test_solver_matches_independent_brute_force_for_single_lane_toy():
    scenario = _scenario()
    plan = solve_geographic_rebalancing(scenario)
    # Independent enumeration of the only relevant departure decision x in {0,1}.
    candidates = []
    for x in range(2):
        served = min(1, x)
        unmet = 1 - served
        cost = x * 10 + unmet * 100
        candidates.append((cost, x, unmet))
    expected = min(candidates)
    assert (plan.objective_cost_toman, plan.transfer_decisions[0].units, plan.total_unmet_units) == expected


def test_historical_asset_transfer_event_contract_requires_complete_completed_timestamps():
    from mepo.estimation.contracts import AssetTransferEventRecord

    with pytest.raises(ValidationError, match="requires actual departure and arrival"):
        AssetTransferEventRecord(
            transfer_event_id="TX-1", asset_id="ASSET-1",
            origin_location_id="ZONE-A", destination_location_id="ZONE-B",
            status="completed",
        )
    record = AssetTransferEventRecord(
        transfer_event_id="TX-2", asset_id="ASSET-1",
        origin_location_id="ZONE-A", destination_location_id="ZONE-B",
        status="completed",
        actual_departure_at="2026-01-01T10:00:00+03:30",
        actual_arrival_at="2026-01-01T15:00:00+03:30",
    )
    assert record.status == "completed"


def test_historical_transfer_csv_template_round_trips_validated_contract(tmp_path):
    import csv
    from mepo.estimation.contracts import AssetTransferEventRecord
    from mepo.estimation.ingestion import read_validated_csv

    path = tmp_path / "asset_transfer_events.csv"
    fields = list(AssetTransferEventRecord.model_fields)
    row = {
        "transfer_event_id": "TX-CSV-1",
        "asset_id": "ASSET-CSV-1",
        "equipment_category": "oxygen_concentrator",
        "origin_location_id": "ZONE-A",
        "destination_location_id": "ZONE-B",
        "status": "completed",
        "actual_departure_at": "2026-01-01T10:00:00+03:30",
        "actual_arrival_at": "2026-01-01T14:00:00+03:30",
    }
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerow(row)
    records = read_validated_csv(path, AssetTransferEventRecord)
    assert len(records) == 1
    assert records[0].asset_id == "ASSET-CSV-1"


def test_completed_transfer_requires_positive_elapsed_time():
    from mepo.estimation.contracts import AssetTransferEventRecord

    with pytest.raises(ValidationError, match="must be later than"):
        AssetTransferEventRecord(
            transfer_event_id="TX-ZERO-TIME", asset_id="ASSET-ZERO",
            origin_location_id="ZONE-A", destination_location_id="ZONE-B", status="completed",
            actual_departure_at="2026-01-01T10:00:00+03:30",
            actual_arrival_at="2026-01-01T10:00:00+03:30",
        )
