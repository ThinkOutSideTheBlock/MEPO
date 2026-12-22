from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from mepo.economics.preventive import (
    MaintenanceTeamCapacity,
    PreventiveMaintenanceScenario,
    PreventiveMaintenanceTask,
    solve_preventive_maintenance_schedule,
)
from mepo.economics.preventive_ingestion import assemble_preventive_maintenance_scenario
from mepo.simulation.contracts import (
    AssetReliabilityPolicy,
    EventSimulationConfig,
    ListingChoiceWeight,
    ScheduledPreventiveMaintenance,
    SimulationListing,
    SimulationSegment,
)
from mepo.simulation.engine import run_simulation
from mepo.simulation.preventive import apply_preventive_maintenance_plan


def _task(task_id: str, asset_id: str, *, skill: str = "biomed", mandatory: bool = True,
          rate: float = 20.0, multiplier: float = 0.2, cost: float = 1_000.0,
          duration: float = 2.0, earliest: int = 0, latest: int = 1,
          min_availability: float | None = None, deferral_penalty: float = 0.0,
          cost_bearer: str = "platform") -> PreventiveMaintenanceTask:
    return PreventiveMaintenanceTask(
        task_id=task_id, asset_id=asset_id, equipment_category="oxygen_concentrator",
        required_skill=skill, earliest_day_index=earliest, latest_day_index=latest,
        duration_hours=duration, maintenance_cost_toman=cost,
        downtime_opportunity_cost_per_hour_toman=500.0,
        failure_rate_per_1000_operating_hours=rate,
        post_maintenance_failure_rate_multiplier=multiplier,
        operating_hours_per_day=12.0,
        expected_corrective_repair_cost_per_failure_toman=50_000.0,
        expected_corrective_repair_downtime_hours=8.0,
        mandatory=mandatory, deferral_penalty_toman=deferral_penalty,
        minimum_expected_availability_fraction=min_availability,
        cost_bearer=cost_bearer, source_note="Synthetic fixture only.",
    )


def _scenario(tasks, *, capacities=(4.0, 4.0), skills=("biomed",), shift=2.0):
    return PreventiveMaintenanceScenario(
        scenario_id="pm-test", horizon_days=len(capacities), annual_discount_rate=0.0,
        data_provenance="synthetic", data_provenance_note="Synthetic software fixture.",
        tasks=tasks,
        teams=[MaintenanceTeamCapacity(
            team_id="TEAM-1", skills=list(skills), daily_capacity_hours=list(capacities), shift_start_hour=shift,
        )],
    )


def _simulation(*, reliability: bool = False, duration_days: float = 1.5) -> EventSimulationConfig:
    policy = []
    if reliability:
        policy = [AssetReliabilityPolicy(
            asset_id="ASSET-1", channel="owned_listing", owner_id=None,
            failure_rate_per_1000_operating_hours=80.0,
            repair_response_delay_min_hours=0.0, repair_response_delay_mode_hours=0.0,
            repair_response_delay_max_hours=0.0, repair_duration_min_hours=3.0,
            repair_duration_mode_hours=3.0, repair_duration_max_hours=3.0,
            repair_cost_per_failure_toman=10_000.0, cost_bearer="platform",
            policy_basis="synthetic_fixture", source_note="Synthetic test only.",
        )]
    return EventSimulationConfig(
        scenario_id="pm-sim", policy_id="test", horizon_days=3, seed=7,
        data_provenance="synthetic", data_provenance_note="Synthetic test fixture.",
        segments=[SimulationSegment(
            segment_id="S-1", equipment_category="oxygen_concentrator", service_zone_id="Z-1",
            arrivals_per_day=8.0, booking_lead_time_hours=0.1, supplier_response_cutoff_hours=0.01,
            no_purchase_probability=0.0,
            listing_choices=[ListingChoiceWeight(listing_id="L-1", probability=1.0)],
            rental_duration_mean_days=duration_days, rental_duration_cv=0.0,
        )],
        listings=[SimulationListing(
            listing_id="L-1", segment_id="S-1", channel="owned_listing", capacity_units=1,
            physical_asset_ids=["ASSET-1"], rental_amount_per_rental_toman=100_000.0,
            delivery_fee_collected_toman=0.0, logistics_cost_per_rental_toman=0.0,
            platform_service_cost_per_rental_toman=0.0, expected_risk_cost_per_rental_toman=0.0,
            commission_rate=0.0, cleaning_hours=0.0,
        )],
        asset_reliability_policies=policy,
    )


def test_shared_team_capacity_schedules_multiple_assets_sequentially_in_same_day():
    plan = solve_preventive_maintenance_schedule(_scenario([
        _task("PM-1", "ASSET-1", earliest=0, latest=0),
        _task("PM-2", "ASSET-2", earliest=0, latest=0),
    ], capacities=(4.0, 0.0)))
    assert plan.termination_status == "optimal"
    assert plan.planned_task_count == 2
    rows = sorted(plan.decisions, key=lambda row: row.start_time_hours)
    assert rows[0].start_time_hours == pytest.approx(2.0)
    assert rows[0].end_time_hours == pytest.approx(4.0)
    assert rows[1].start_time_hours == pytest.approx(4.0)
    assert rows[1].end_time_hours == pytest.approx(6.0)
    assert rows[0].selected_team_id == rows[1].selected_team_id == "TEAM-1"


def test_team_daily_capacity_is_shared_across_equipment_categories():
    first = _task("PM-OXY", "ASSET-OXY", earliest=0, latest=1, duration=3.0)
    second = _task("PM-WHEEL", "ASSET-WHEEL", earliest=0, latest=1, duration=3.0)
    payload = _scenario([first, second], capacities=(4.0, 4.0)).model_dump(mode="python")
    payload["tasks"][1]["equipment_category"] = "wheelchair"
    plan = solve_preventive_maintenance_schedule(payload)
    assert plan.termination_status == "optimal"
    assert len({row.selected_day_index for row in plan.decisions}) == 2


def test_optional_task_is_deferred_when_risk_reduction_does_not_cover_cost():
    plan = solve_preventive_maintenance_schedule(_scenario([
        _task("PM-OPTIONAL", "ASSET-1", mandatory=False, rate=0.0, cost=10_000.0, multiplier=0.0),
    ]))
    assert plan.termination_status == "optimal"
    assert plan.deferred_task_count == 1
    assert plan.decisions[0].status == "deferred"
    assert plan.decisions[0].selected_team_id is None


def test_mandatory_task_with_no_available_team_hours_returns_infeasible():
    plan = solve_preventive_maintenance_schedule(_scenario([
        _task("PM-MANDATORY", "ASSET-1", mandatory=True, earliest=0, latest=0),
    ], capacities=(0.0, 0.0)))
    assert plan.termination_status == "infeasible"
    assert plan.objective_total_expected_cost_npv_toman is None


def test_minimum_availability_can_remove_all_schedule_candidates():
    plan = solve_preventive_maintenance_schedule(_scenario([
        _task("PM-FLOOR", "ASSET-1", earliest=0, latest=0, rate=300.0,
              min_availability=0.99, duration=4.0),
    ], capacities=(4.0, 0.0)))
    assert plan.termination_status == "infeasible"


def test_post_maintenance_multiplier_reduces_expected_failure_cost():
    task = _task("PM-1", "ASSET-1", rate=40.0, multiplier=0.1, mandatory=True)
    plan = solve_preventive_maintenance_schedule(_scenario([task]))
    decision = plan.decisions[0]
    assert decision.status == "scheduled"
    assert decision.expected_cost_savings_vs_no_maintenance_toman > 0
    assert decision.post_maintenance_failure_rate_multiplier == pytest.approx(0.1)


def test_duplicate_physical_asset_tasks_in_same_horizon_are_rejected():
    with pytest.raises(ValidationError, match="one preventive-maintenance task per physical asset"):
        _scenario([_task("PM-1", "ASSET-1"), _task("PM-2", "ASSET-1")])


def test_team_capacity_vector_must_match_horizon():
    payload = _scenario([_task("PM-1", "ASSET-1", latest=1)], capacities=(4.0, 4.0)).model_dump(mode="python")
    payload["teams"][0]["daily_capacity_hours"] = [4.0]
    with pytest.raises(ValidationError, match="must match horizon_days"):
        PreventiveMaintenanceScenario.model_validate(payload)


def test_maintenance_window_blocks_asset_and_charges_platform_direct_cost():
    base = _simulation()
    window = ScheduledPreventiveMaintenance(
        task_id="PM-1", asset_id="ASSET-1", action_kind="preventive_maintenance",
        team_id="TEAM-1", start_time_hours=0.0, end_time_hours=6.0,
        direct_cost_toman=2_000.0, post_maintenance_failure_rate_multiplier=0.25,
        cost_bearer="platform", source_note="Synthetic fixture.",
    )
    model = base.model_copy(update={"scheduled_preventive_maintenance": [window]})
    model = EventSimulationConfig.model_validate(model.model_dump(mode="json"))
    report = run_simulation(model, replications=1, capture_event_log=True)
    replication = report.replication_results[0]
    assert replication.metrics["preventive_maintenance_started"] == 1
    assert replication.metrics["preventive_maintenance_completed"] == 1
    assert replication.metrics["preventive_maintenance_missed"] == 0
    assert replication.metrics["preventive_maintenance_downtime_hours"] == pytest.approx(6.0)
    assert replication.metrics["platform_borne_preventive_maintenance_cost_toman"] == pytest.approx(2_000.0)
    assert replication.metrics["effective_failure_rate_multiplier_at_horizon"] == pytest.approx(0.25)
    assert replication.per_asset[0]["preventive_maintenance_count_completed"] == 1
    assert [row["event_type"] for row in replication.event_log if "preventive_maintenance" in row["event_type"]] == [
        "preventive_maintenance_started", "preventive_maintenance_completed",
    ]


def test_maintenance_window_is_missed_when_asset_is_still_on_rental():
    base = _simulation(duration_days=1.5)
    window = ScheduledPreventiveMaintenance(
        task_id="PM-LATE", asset_id="ASSET-1", action_kind="preventive_maintenance",
        team_id="TEAM-1", start_time_hours=12.0, end_time_hours=14.0,
        direct_cost_toman=2_000.0, post_maintenance_failure_rate_multiplier=0.1,
        cost_bearer="platform", source_note="Synthetic fixture.",
    )
    payload = base.model_dump(mode="json")
    payload["scheduled_preventive_maintenance"] = [window.model_dump(mode="json")]
    report = run_simulation(EventSimulationConfig.model_validate(payload), replications=1, capture_event_log=True)
    replication = report.replication_results[0]
    assert replication.metrics["preventive_maintenance_missed"] == 1
    assert replication.metrics["preventive_maintenance_started"] == 0
    assert replication.metrics["effective_failure_rate_multiplier_at_horizon"] == pytest.approx(1.0)
    assert replication.metrics["preventive_maintenance_cost_toman"] == 0.0


def test_scheduled_maintenance_reduces_subsequent_failure_intensity_after_completion():
    base = _simulation(reliability=True, duration_days=0.2)
    window = ScheduledPreventiveMaintenance(
        task_id="PM-REDUCE", asset_id="ASSET-1", action_kind="inspection",
        team_id="TEAM-1", start_time_hours=0.0, end_time_hours=1.0,
        direct_cost_toman=0.0, post_maintenance_failure_rate_multiplier=0.05,
        cost_bearer="platform", source_note="Synthetic fixture.",
    )
    payload = base.model_dump(mode="json")
    payload["scheduled_preventive_maintenance"] = [window.model_dump(mode="json")]
    with_pm = run_simulation(EventSimulationConfig.model_validate(payload), replications=5)
    assert with_pm.aggregate_metrics["preventive_maintenance_completed"].mean == pytest.approx(1.0)
    assert with_pm.aggregate_metrics["effective_failure_rate_multiplier_at_horizon"].mean == pytest.approx(0.05)


def test_event_config_rejects_unknown_asset_and_overlapping_asset_or_team_windows():
    base = _simulation()
    unknown = ScheduledPreventiveMaintenance(
        task_id="PM-X", asset_id="UNKNOWN", action_kind="inspection", team_id="TEAM-1",
        start_time_hours=0, end_time_hours=1, direct_cost_toman=0,
        source_note="test",
    )
    payload = base.model_dump(mode="json")
    payload["scheduled_preventive_maintenance"] = [unknown.model_dump(mode="json")]
    with pytest.raises(ValidationError, match="unknown asset"):
        EventSimulationConfig.model_validate(payload)

    one = ScheduledPreventiveMaintenance(
        task_id="PM-1", asset_id="ASSET-1", action_kind="inspection", team_id="TEAM-1",
        start_time_hours=0, end_time_hours=2, direct_cost_toman=0, source_note="test",
    )
    two = ScheduledPreventiveMaintenance(
        task_id="PM-2", asset_id="ASSET-1", action_kind="inspection", team_id="TEAM-2",
        start_time_hours=1, end_time_hours=3, direct_cost_toman=0, source_note="test",
    )
    payload = base.model_dump(mode="json")
    payload["scheduled_preventive_maintenance"] = [one.model_dump(mode="json"), two.model_dump(mode="json")]
    with pytest.raises(ValidationError, match="windows overlap for asset"):
        EventSimulationConfig.model_validate(payload)


def test_event_config_rejects_overlapping_team_windows_on_different_assets():
    base = _simulation()
    # Add a second asset through a second owned listing on the same segment.
    listing2 = base.listings[0].model_copy(update={"listing_id": "L-2", "physical_asset_ids": ["ASSET-2"]})
    segment = base.segments[0].model_copy(update={
        "listing_choices": [ListingChoiceWeight(listing_id="L-1", probability=0.5), ListingChoiceWeight(listing_id="L-2", probability=0.5)]
    })
    payload = base.model_dump(mode="json")
    payload["segments"] = [segment.model_dump(mode="json")]
    payload["listings"] = [base.listings[0].model_dump(mode="json"), listing2.model_dump(mode="json")]
    a = ScheduledPreventiveMaintenance(task_id="PM-A", asset_id="ASSET-1", action_kind="inspection", team_id="TEAM-1", start_time_hours=0, end_time_hours=2, direct_cost_toman=0, source_note="test")
    b = ScheduledPreventiveMaintenance(task_id="PM-B", asset_id="ASSET-2", action_kind="inspection", team_id="TEAM-1", start_time_hours=1, end_time_hours=3, direct_cost_toman=0, source_note="test")
    payload["scheduled_preventive_maintenance"] = [a.model_dump(mode="json"), b.model_dump(mode="json")]
    with pytest.raises(ValidationError, match="windows overlap for team"):
        EventSimulationConfig.model_validate(payload)


def test_owner_borne_preventive_cost_is_only_allowed_for_third_party_assets():
    base = _simulation()
    window = ScheduledPreventiveMaintenance(
        task_id="PM-OWNER", asset_id="ASSET-1", action_kind="preventive_maintenance",
        team_id="OWNER-TEAM", start_time_hours=0.0, end_time_hours=1.0,
        direct_cost_toman=500.0, cost_bearer="owner", source_note="test",
    )
    payload = base.model_dump(mode="json")
    payload["scheduled_preventive_maintenance"] = [window.model_dump(mode="json")]
    with pytest.raises(ValidationError, match="only valid for third-party"):
        EventSimulationConfig.model_validate(payload)


def test_planner_to_simulation_adapter_transfers_schedule_and_cost():
    plan = solve_preventive_maintenance_schedule(_scenario([
        _task("PM-1", "ASSET-1", earliest=0, latest=0, cost=1234.0),
    ], capacities=(4.0, 0.0)))
    assert plan.termination_status == "optimal"
    config = apply_preventive_maintenance_plan(_simulation(), plan)
    assert len(config.scheduled_preventive_maintenance) == 1
    item = config.scheduled_preventive_maintenance[0]
    assert item.asset_id == "ASSET-1"
    assert item.direct_cost_toman == pytest.approx(1234.0)
    assert item.post_maintenance_failure_rate_multiplier == pytest.approx(0.2)


def test_planner_refuses_time_limited_or_infeasible_plan_adapter():
    plan = solve_preventive_maintenance_schedule(_scenario([
        _task("PM-1", "ASSET-1", earliest=0, latest=0),
    ], capacities=(0.0, 0.0)))
    assert plan.termination_status == "infeasible"
    with pytest.raises(ValueError, match="only an optimal"):
        apply_preventive_maintenance_plan(_simulation(), plan)


def test_csv_scenario_assembler_reads_tasks_and_team_capacity(tmp_path: Path):
    metadata = {
        "scenario_id": "csv-pm", "horizon_days": 2, "annual_discount_rate": 0.0,
        "data_provenance": "synthetic", "data_provenance_note": "Synthetic CSV fixture.",
    }
    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
    task_path = tmp_path / "tasks.csv"
    with task_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "task_id", "asset_id", "equipment_category", "required_skill", "earliest_day_index", "latest_day_index",
            "duration_hours", "maintenance_cost_toman", "downtime_opportunity_cost_per_hour_toman",
            "failure_rate_per_1000_operating_hours", "post_maintenance_failure_rate_multiplier", "operating_hours_per_day",
            "expected_corrective_repair_cost_per_failure_toman", "expected_corrective_repair_downtime_hours", "mandatory",
            "deferral_penalty_toman", "minimum_expected_availability_fraction", "cost_bearer", "action_kind", "source_note",
        ], lineterminator="\n")
        writer.writeheader()
        writer.writerow({
            "task_id": "PM-1", "asset_id": "ASSET-1", "equipment_category": "oxygen_concentrator",
            "required_skill": "biomed", "earliest_day_index": 0, "latest_day_index": 1,
            "duration_hours": 2, "maintenance_cost_toman": 1000,
            "downtime_opportunity_cost_per_hour_toman": 500,
            "failure_rate_per_1000_operating_hours": 20,
            "post_maintenance_failure_rate_multiplier": 0.2, "operating_hours_per_day": 12,
            "expected_corrective_repair_cost_per_failure_toman": 50000,
            "expected_corrective_repair_downtime_hours": 8, "mandatory": "true",
            "deferral_penalty_toman": 0, "minimum_expected_availability_fraction": "",
            "cost_bearer": "platform", "action_kind": "preventive_maintenance", "source_note": "Synthetic CSV fixture.",
        })
    team_path = tmp_path / "teams.csv"
    with team_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["team_id", "skills_json", "daily_capacity_hours_json", "shift_start_hour"], lineterminator="\n")
        writer.writeheader()
        writer.writerow({"team_id": "TEAM-1", "skills_json": '["biomed"]', "daily_capacity_hours_json": "[4,4]", "shift_start_hour": 2})
    scenario = assemble_preventive_maintenance_scenario(metadata_path=metadata_path, tasks_path=task_path, teams_path=team_path)
    assert scenario.scenario_id == "csv-pm"
    assert scenario.tasks[0].asset_id == "ASSET-1"
    assert scenario.teams[0].daily_capacity_hours == [4.0, 4.0]


def test_adapter_rejects_extra_direct_cost_override_ids():
    plan = solve_preventive_maintenance_schedule(_scenario([
        _task("PM-1", "ASSET-1", earliest=0, latest=0, cost=1234.0),
    ], capacities=(4.0, 0.0)))
    with pytest.raises(ValueError, match="keys must exactly match"):
        apply_preventive_maintenance_plan(
            _simulation(), plan, direct_cost_by_task_toman={"PM-1": 1000.0, "UNUSED": 500.0}
        )


def test_event_config_rejects_preventive_window_overlapping_asset_transfer():
    from mepo.simulation.contracts import AssetInitialLocation, ScheduledAssetTransfer, TransferLane

    base = _simulation()
    second_segment = base.segments[0].model_copy(update={
        "segment_id": "S-2",
        "service_zone_id": "Z-2",
        "listing_choices": [ListingChoiceWeight(listing_id="L-2", probability=1.0)],
    })
    second_listing = base.listings[0].model_copy(update={"listing_id": "L-2", "segment_id": "S-2"})
    payload = base.model_dump(mode="json")
    payload["segments"] = [base.segments[0].model_dump(mode="json"), second_segment.model_dump(mode="json")]
    payload["listings"] = [base.listings[0].model_dump(mode="json"), second_listing.model_dump(mode="json")]
    payload["transfer_lanes"] = [TransferLane(
        lane_id="Z1-Z2", origin_zone_id="Z-1", destination_zone_id="Z-2",
        travel_time_hours=1.0, cost_per_asset_toman=100.0, max_units_per_day=1,
    ).model_dump(mode="json")]
    payload["asset_initial_locations"] = [AssetInitialLocation(asset_id="ASSET-1", zone_id="Z-1").model_dump(mode="json")]
    payload["scheduled_asset_transfers"] = [ScheduledAssetTransfer(
        transfer_id="MOVE-1", asset_id="ASSET-1", lane_id="Z1-Z2",
        departure_time_hours=1.0, asset_lock_time_hours=0.5,
        planned_arrival_time_hours=3.0,
    ).model_dump(mode="json")]
    payload["scheduled_preventive_maintenance"] = [ScheduledPreventiveMaintenance(
        task_id="PM-OVERLAP", asset_id="ASSET-1", action_kind="inspection", team_id="TEAM-1",
        start_time_hours=2.0, end_time_hours=2.5, direct_cost_toman=0.0,
        source_note="Synthetic fixture.",
    ).model_dump(mode="json")]
    with pytest.raises(ValidationError, match="overlaps a scheduled asset transfer"):
        EventSimulationConfig.model_validate(payload)


def test_simulation_csv_assembler_loads_scheduled_preventive_maintenance(tmp_path: Path):
    from mepo.simulation.ingestion import (
        CHOICE_HEADER, LISTING_HEADER, SEGMENT_HEADER, SUPPLIER_HEADER,
        SCHEDULED_PREVENTIVE_MAINTENANCE_HEADER, assemble_simulation_config,
    )

    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(json.dumps({
        "scenario_id": "pm-csv-sim", "policy_id": "pm-policy", "horizon_days": 2,
        "seed": 21, "data_provenance": "synthetic", "data_provenance_note": "Synthetic CSV fixture.",
    }), encoding="utf-8")

    segment_path = tmp_path / "segments.csv"
    with segment_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SEGMENT_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerow({
            "segment_id": "S-1", "equipment_category": "oxygen_concentrator", "service_zone_id": "Z-1",
            "timezone_name": "Asia/Tehran", "arrivals_per_day": 0.5,
            "booking_lead_time_hours": 2, "supplier_response_cutoff_hours": 0.5,
            "no_purchase_probability": 0, "customer_cancel_probability": 0,
            "rental_duration_mean_days": 0.5, "rental_duration_cv": 0,
            "extension_probability": 0, "extension_days_min": 1, "extension_days_max": 1,
            "customer_service_tolerance_hours": 2, "hourly_arrival_multipliers_json": "[" + ",".join(["1"] * 24) + "]",
            "weekday_arrival_multipliers_json": "[1,1,1,1,1,1,1]", "start_weekday_index": 0,
        })

    choice_path = tmp_path / "choices.csv"
    with choice_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=CHOICE_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerow({"segment_id": "S-1", "listing_id": "L-1", "choice_probability": 1})

    listing_path = tmp_path / "listings.csv"
    with listing_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=LISTING_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerow({
            "listing_id": "L-1", "segment_id": "S-1", "channel": "owned_listing", "owner_id": "",
            "capacity_units": 1, "physical_asset_ids_json": '["ASSET-1"]',
            "rental_duration_km_curve_json": "[]", "duration_profile_source_note": "",
            "rental_amount_per_rental_toman": 100000, "delivery_fee_collected_toman": 0,
            "logistics_cost_per_rental_toman": 0, "platform_service_cost_per_rental_toman": 0,
            "expected_risk_cost_per_rental_toman": 0, "commission_rate": 0,
            "delivery_delay_min_hours": 0, "delivery_delay_mode_hours": 0,
            "delivery_delay_max_hours": 0, "cleaning_hours": 0, "maintenance_probability": 0,
            "maintenance_downtime_min_hours": 0, "maintenance_downtime_max_hours": 0,
        })

    supplier_path = tmp_path / "suppliers.csv"
    with supplier_path.open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream, lineterminator="\n").writerow(SUPPLIER_HEADER)

    pm_path = tmp_path / "scheduled_pm.csv"
    with pm_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SCHEDULED_PREVENTIVE_MAINTENANCE_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerow({
            "task_id": "PM-CSV", "asset_id": "ASSET-1", "action_kind": "inspection", "team_id": "TEAM-1",
            "start_time_hours": 0, "end_time_hours": 1.5, "direct_cost_toman": 500,
            "post_maintenance_failure_rate_multiplier": 0.3, "cost_bearer": "platform",
            "source_note": "Synthetic CSV fixture.",
        })

    config = assemble_simulation_config(
        metadata_path=metadata_path, segments_path=segment_path, choices_path=choice_path,
        listings_path=listing_path, suppliers_path=supplier_path,
        scheduled_preventive_maintenance_path=pm_path,
    )
    assert len(config.scheduled_preventive_maintenance) == 1
    assert config.scheduled_preventive_maintenance[0].task_id == "PM-CSV"
    assert config.scheduled_preventive_maintenance[0].post_maintenance_failure_rate_multiplier == pytest.approx(0.3)
