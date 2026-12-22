"""Synthetic end-to-end demo for condition assessment and spare-aware maintenance."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

from mepo.economics.condition import (
    AssetConditionObservation, AssetConditionPolicy, assess_asset_conditions,
    apply_condition_assessments_to_preventive_scenario,
)
from mepo.economics.preventive import (
    MaintenanceTeamCapacity, PreventiveMaintenanceScenario, PreventiveMaintenanceTask,
)
from mepo.economics.spares import (
    MaintenancePartRequirement, SpareAwareMaintenanceScenario, SparePartInventory,
    SparePartSupplierOption, solve_spare_aware_maintenance,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "0.22" / "condition_spares"


def main() -> None:
    as_of = datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc)
    observations = [
        AssetConditionObservation(
            observation_id="COND-OXY-01", asset_id="ASSET-OXY-01",
            observed_at=datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc),
            degradation_index=0.72, measurement_basis="inspection_composite",
            source_note="Synthetic normalized inspection index.",
        ),
        AssetConditionObservation(
            observation_id="COND-OXY-02", asset_id="ASSET-OXY-01",
            observed_at=datetime(2026, 12, 22, 7, 0, tzinfo=timezone.utc),
            degradation_index=0.82, measurement_basis="inspection_composite",
            source_note="Synthetic normalized inspection index.",
        ),
        AssetConditionObservation(
            observation_id="COND-WCH-01", asset_id="ASSET-WCH-01",
            observed_at=datetime(2026, 12, 22, 7, 30, tzinfo=timezone.utc),
            degradation_index=0.31, measurement_basis="sensor_composite",
            source_note="Synthetic normalized condition index.",
        ),
    ]
    policies = [
        AssetConditionPolicy(
            asset_id="ASSET-OXY-01", baseline_failure_rate_per_1000_operating_hours=18.0,
            warning_threshold=0.45, maintenance_trigger_threshold=0.65, critical_threshold=0.90,
            multiplier_at_critical=3.0, severity_exponent=1.4, max_observation_age_days=7,
            source_note="Synthetic analyst calibration; not an empirical hazard curve.",
        ),
        AssetConditionPolicy(
            asset_id="ASSET-WCH-01", baseline_failure_rate_per_1000_operating_hours=12.0,
            warning_threshold=0.45, maintenance_trigger_threshold=0.65, critical_threshold=0.90,
            multiplier_at_critical=2.0, severity_exponent=1.2, max_observation_age_days=7,
            source_note="Synthetic analyst calibration; not an empirical hazard curve.",
        ),
    ]
    condition_report = assess_asset_conditions(
        observations, policies, as_of=as_of, data_provenance="synthetic",
        data_provenance_note="Synthetic fixtures only; condition index and hazard curve are not observed data.",
    )
    base = PreventiveMaintenanceScenario(
        scenario_id="synthetic-condition-spares-0-22", horizon_days=3, annual_discount_rate=0.12,
        data_provenance="synthetic",
        data_provenance_note="Synthetic preventive tasks and technician capacity.",
        teams=[MaintenanceTeamCapacity(
            team_id="BIOMED-TEAM-01", skills=["respiratory", "mobility"],
            daily_capacity_hours=[4.0, 4.0, 4.0], shift_start_hour=0.0,
        )],
        tasks=[
            PreventiveMaintenanceTask(
                task_id="PM-OXY-01", asset_id="ASSET-OXY-01", equipment_category="oxygen_concentrator",
                required_skill="respiratory", earliest_day_index=0, latest_day_index=2,
                duration_hours=2.0, maintenance_cost_toman=24_000.0,
                downtime_opportunity_cost_per_hour_toman=1_000.0,
                failure_rate_per_1000_operating_hours=18.0,
                post_maintenance_failure_rate_multiplier=0.35, operating_hours_per_day=16.0,
                expected_corrective_repair_cost_per_failure_toman=150_000.0,
                expected_corrective_repair_downtime_hours=18.0, mandatory=True,
                source_note="Synthetic task assumptions.",
            ),
            PreventiveMaintenanceTask(
                task_id="PM-WCH-01", asset_id="ASSET-WCH-01", equipment_category="wheelchair",
                required_skill="mobility", earliest_day_index=0, latest_day_index=2,
                duration_hours=1.5, maintenance_cost_toman=12_000.0,
                downtime_opportunity_cost_per_hour_toman=300.0,
                failure_rate_per_1000_operating_hours=12.0,
                post_maintenance_failure_rate_multiplier=0.50, operating_hours_per_day=10.0,
                expected_corrective_repair_cost_per_failure_toman=35_000.0,
                expected_corrective_repair_downtime_hours=6.0, mandatory=True,
                source_note="Synthetic task assumptions.",
            ),
        ],
    )
    condition_adjusted = apply_condition_assessments_to_preventive_scenario(base, condition_report)
    scenario = SpareAwareMaintenanceScenario(
        maintenance_scenario=condition_adjusted,
        part_requirements=[
            MaintenancePartRequirement(task_id="PM-OXY-01", part_id="FILTER-OXY", location_id="DEPOT-1",
                                       quantity_units=1, source_note="One filter required per synthetic service."),
            MaintenancePartRequirement(task_id="PM-WCH-01", part_id="TIRE-WCH", location_id="DEPOT-1",
                                       quantity_units=2, source_note="Two tires required per synthetic service."),
        ],
        inventories=[
            SparePartInventory(part_id="FILTER-OXY", location_id="DEPOT-1", initial_on_hand_units=0,
                               safety_stock_units=0, holding_cost_per_unit_day_toman=100.0,
                               source_note="Synthetic initial stock."),
            SparePartInventory(part_id="TIRE-WCH", location_id="DEPOT-1", initial_on_hand_units=2,
                               safety_stock_units=0, holding_cost_per_unit_day_toman=50.0,
                               source_note="Synthetic initial stock."),
        ],
        supplier_options=[
            SparePartSupplierOption(
                supplier_id="SUP-RESP-01", part_id="FILTER-OXY", location_id="DEPOT-1",
                lead_time_days=1, unit_cost_toman=8_000.0, fixed_order_cost_toman=2_000.0,
                minimum_order_quantity=1, maximum_order_quantity=5, supplier_daily_capacity_units=5,
                source_note="Synthetic delivered spare-part offer.",
            ),
            SparePartSupplierOption(
                supplier_id="SUP-MOB-01", part_id="TIRE-WCH", location_id="DEPOT-1",
                lead_time_days=0, unit_cost_toman=1_500.0, fixed_order_cost_toman=500.0,
                minimum_order_quantity=1, maximum_order_quantity=10, supplier_daily_capacity_units=10,
                source_note="Synthetic delivered spare-part offer.",
            ),
        ],
        data_provenance="synthetic",
        data_provenance_note="Synthetic condition, maintenance, inventory and supplier fixtures only.",
    )
    plan = solve_spare_aware_maintenance(scenario)
    if plan.termination_status != "optimal":
        raise RuntimeError(f"condition/spare demo did not solve optimally: {plan.termination_status}: {plan.solver_message}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "condition_assessment_report.json").write_text(condition_report.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "condition_adjusted_maintenance_scenario.json").write_text(condition_adjusted.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "spare_aware_maintenance_scenario.json").write_text(scenario.model_dump_json(indent=2), encoding="utf-8")
    (OUT / "spare_aware_maintenance_plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    with (OUT / "condition_assessments.csv").open("w", newline="", encoding="utf-8") as stream:
        rows = [row.model_dump(mode="json") for row in condition_report.assessments]
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    print(f"Condition assessed={condition_report.assessed_count}; unknown={condition_report.unknown_count}")
    print(f"Plan status={plan.termination_status}; orders={len(plan.purchase_orders)}")
    print(f"Total system cost NPV (Toman)={plan.objective_total_system_cost_npv_toman:,.2f}")
    print(f"Scheduled tasks={plan.maintenance_plan.planned_task_count}; wrote {OUT}")


if __name__ == "__main__":
    main()
