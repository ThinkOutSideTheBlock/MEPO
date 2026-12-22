"""Synthetic end-to-end demo: plan preventive maintenance, then simulate it."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from mepo.economics.preventive import (
    MaintenanceTeamCapacity, PreventiveMaintenanceScenario, PreventiveMaintenanceTask,
    solve_preventive_maintenance_schedule,
)
from mepo.simulation.contracts import (
    AssetReliabilityPolicy, EventSimulationConfig, ListingChoiceWeight,
    SimulationListing, SimulationSegment,
)
from mepo.simulation.engine import run_simulation
from mepo.simulation.preventive import apply_preventive_maintenance_plan

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "0.21" / "preventive_maintenance"


def main() -> None:
    scenario = PreventiveMaintenanceScenario(
        scenario_id="synthetic-preventive-maintenance-demo",
        horizon_days=3,
        annual_discount_rate=0.12,
        data_provenance="synthetic",
        data_provenance_note="Deterministic software fixture; not observed equipment reliability or technician capacity.",
        teams=[MaintenanceTeamCapacity(
            team_id="BIOMED-TEAM-01",
            skills=["respiratory", "mobility"],
            daily_capacity_hours=[4.0, 4.0, 0.0],
            shift_start_hour=0.0,
        )],
        tasks=[
            PreventiveMaintenanceTask(
                task_id="PM-OXY-001", asset_id="ASSET-OXY-01",
                equipment_category="oxygen_concentrator", required_skill="respiratory",
                earliest_day_index=0, latest_day_index=1, duration_hours=2.0,
                maintenance_cost_toman=25_000.0,
                downtime_opportunity_cost_per_hour_toman=1_000.0,
                failure_rate_per_1000_operating_hours=12.0,
                post_maintenance_failure_rate_multiplier=0.30,
                operating_hours_per_day=16.0,
                expected_corrective_repair_cost_per_failure_toman=150_000.0,
                expected_corrective_repair_downtime_hours=18.0,
                mandatory=True, cost_bearer="platform",
                action_kind="preventive_maintenance",
                source_note="Synthetic example assumptions only.",
            ),
            PreventiveMaintenanceTask(
                task_id="PM-WCH-001", asset_id="ASSET-WCH-01",
                equipment_category="wheelchair", required_skill="mobility",
                earliest_day_index=0, latest_day_index=1, duration_hours=1.5,
                maintenance_cost_toman=10_000.0,
                downtime_opportunity_cost_per_hour_toman=300.0,
                failure_rate_per_1000_operating_hours=22.0,
                post_maintenance_failure_rate_multiplier=0.45,
                operating_hours_per_day=10.0,
                expected_corrective_repair_cost_per_failure_toman=30_000.0,
                expected_corrective_repair_downtime_hours=6.0,
                mandatory=True, cost_bearer="platform",
                action_kind="inspection",
                source_note="Synthetic example assumptions only.",
            ),
        ],
    )
    plan = solve_preventive_maintenance_schedule(scenario)
    if plan.termination_status != "optimal":
        raise RuntimeError(f"synthetic maintenance plan did not solve optimally: {plan.termination_status}")

    simulation = EventSimulationConfig(
        scenario_id="synthetic-reliability-aware-maintenance-demo",
        policy_id="preventive-maintenance-policy",
        horizon_days=3, seed=21021, annual_discount_rate=0.12,
        data_provenance="synthetic",
        data_provenance_note="Synthetic software fixture; no real service or rental observations.",
        segments=[
            SimulationSegment(
                segment_id="S-OXY", equipment_category="oxygen_concentrator", service_zone_id="ZONE-1",
                arrivals_per_day=0.8, booking_lead_time_hours=0.5, supplier_response_cutoff_hours=0.05,
                no_purchase_probability=0.0,
                listing_choices=[ListingChoiceWeight(listing_id="L-OXY", probability=1.0)],
                rental_duration_mean_days=0.25, rental_duration_cv=0.0,
            ),
            SimulationSegment(
                segment_id="S-WCH", equipment_category="wheelchair", service_zone_id="ZONE-1",
                arrivals_per_day=0.8, booking_lead_time_hours=0.5, supplier_response_cutoff_hours=0.05,
                no_purchase_probability=0.0,
                listing_choices=[ListingChoiceWeight(listing_id="L-WCH", probability=1.0)],
                rental_duration_mean_days=0.20, rental_duration_cv=0.0,
            ),
        ],
        listings=[
            SimulationListing(
                listing_id="L-OXY", segment_id="S-OXY", channel="owned_listing", capacity_units=1,
                physical_asset_ids=["ASSET-OXY-01"], rental_amount_per_rental_toman=70_000.0,
                delivery_fee_collected_toman=0.0, logistics_cost_per_rental_toman=8_000.0,
                platform_service_cost_per_rental_toman=5_000.0,
                expected_risk_cost_per_rental_toman=0.0, commission_rate=0.0,
                cleaning_hours=1.0,
            ),
            SimulationListing(
                listing_id="L-WCH", segment_id="S-WCH", channel="owned_listing", capacity_units=1,
                physical_asset_ids=["ASSET-WCH-01"], rental_amount_per_rental_toman=35_000.0,
                delivery_fee_collected_toman=0.0, logistics_cost_per_rental_toman=3_000.0,
                platform_service_cost_per_rental_toman=2_000.0,
                expected_risk_cost_per_rental_toman=0.0, commission_rate=0.0,
                cleaning_hours=0.5,
            ),
        ],
        asset_reliability_policies=[
            AssetReliabilityPolicy(
                asset_id="ASSET-OXY-01", channel="owned_listing", owner_id=None,
                failure_rate_per_1000_operating_hours=12.0,
                repair_response_delay_min_hours=0.0, repair_response_delay_mode_hours=0.0,
                repair_response_delay_max_hours=0.0,
                repair_duration_min_hours=6.0, repair_duration_mode_hours=6.0,
                repair_duration_max_hours=6.0, repair_cost_per_failure_toman=150_000.0,
                cost_bearer="platform", policy_basis="synthetic_fixture",
                source_note="Synthetic reliability parameters; not empirical.",
            ),
            AssetReliabilityPolicy(
                asset_id="ASSET-WCH-01", channel="owned_listing", owner_id=None,
                failure_rate_per_1000_operating_hours=22.0,
                repair_response_delay_min_hours=0.0, repair_response_delay_mode_hours=0.0,
                repair_response_delay_max_hours=0.0,
                repair_duration_min_hours=3.0, repair_duration_mode_hours=3.0,
                repair_duration_max_hours=3.0, repair_cost_per_failure_toman=30_000.0,
                cost_bearer="platform", policy_basis="synthetic_fixture",
                source_note="Synthetic reliability parameters; not empirical.",
            ),
        ],
    )
    with_pm = apply_preventive_maintenance_plan(simulation, plan)
    without_pm = simulation
    baseline_report = run_simulation(without_pm, replications=40, capture_event_log=False)
    preventive_report = run_simulation(with_pm, replications=40, capture_event_log=False)
    trace = run_simulation(with_pm, replications=1, capture_event_log=True)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "preventive_maintenance_scenario.json").write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "preventive_maintenance_plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "simulation_config_with_maintenance.json").write_text(with_pm.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "baseline_simulation_report.json").write_text(baseline_report.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "preventive_simulation_report.json").write_text(preventive_report.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "event_trace.json").write_text(trace.replication_results[0].model_dump_json(indent=2), encoding="utf-8")
    with (OUT / "policy_comparison.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = ["policy", "deliveries_mean", "failures_mean", "repair_downtime_mean_hours",
                  "preventive_downtime_mean_hours", "preventive_cost_mean_toman", "missed_pm_mean",
                  "platform_contribution_mean_toman"]
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for name, report in [("no_preventive_maintenance", baseline_report), ("planned_preventive_maintenance", preventive_report)]:
            metrics = report.aggregate_metrics
            writer.writerow({
                "policy": name,
                "deliveries_mean": metrics["deliveries_completed"].mean,
                "failures_mean": metrics["asset_failure_events"].mean,
                "repair_downtime_mean_hours": metrics["asset_repair_downtime_hours"].mean,
                "preventive_downtime_mean_hours": metrics["preventive_maintenance_downtime_hours"].mean,
                "preventive_cost_mean_toman": metrics["preventive_maintenance_cost_toman"].mean,
                "missed_pm_mean": metrics["preventive_maintenance_missed"].mean,
                "platform_contribution_mean_toman": metrics["platform_contribution_toman"].mean,
            })
    print(f"Planner objective (Toman NPV)={plan.objective_total_expected_cost_npv_toman:,.2f}")
    print(f"Maintenance windows scheduled={plan.planned_task_count}; total downtime={plan.total_scheduled_downtime_hours:.2f}h")
    print(f"Wrote synthetic planner/simulation demo to {OUT}")


if __name__ == "__main__":
    main()
