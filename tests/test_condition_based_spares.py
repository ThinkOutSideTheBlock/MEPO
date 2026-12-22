from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from mepo.economics.condition import (
    AssetConditionObservation, AssetConditionPolicy, assess_asset_conditions,
    apply_condition_assessments_to_preventive_scenario,
    apply_condition_assessments_to_reliability_output,
)
from mepo.economics.preventive import (
    MaintenanceTeamCapacity, PreventiveMaintenanceScenario, PreventiveMaintenanceTask,
)
from mepo.economics.reliability import estimate_asset_reliability
from mepo.economics.spares import (
    MaintenancePartRequirement, SpareAwareMaintenanceScenario, SparePartInventory,
    SparePartSupplierOption, solve_spare_aware_maintenance,
)
from mepo.estimation.contracts import AssetRegistryRecord, AssetServiceEventRecord
from mepo.simulation.reliability import build_asset_reliability_policies

UTC = timezone.utc
AS_OF = datetime(2026, 12, 22, 12, tzinfo=UTC)


def _policy(asset_id="A-1", **overrides):
    data = dict(
        asset_id=asset_id, baseline_failure_rate_per_1000_operating_hours=20.0,
        warning_threshold=0.4, maintenance_trigger_threshold=0.65,
        critical_threshold=0.9, multiplier_at_critical=3.0,
        severity_exponent=1.0, max_observation_age_days=7,
        trend_window_days=90, source_note="Synthetic condition calibration fixture.",
    )
    data.update(overrides)
    return AssetConditionPolicy(**data)


def _obs(asset_id="A-1", *, days_ago=0, score=0.7, observation_id="O-1"):
    return AssetConditionObservation(
        observation_id=observation_id, asset_id=asset_id,
        observed_at=AS_OF - timedelta(days=days_ago), degradation_index=score,
        measurement_basis="inspection_composite", source_note="Synthetic observation.",
    )


def _maintenance_scenario(tasks=None, *, horizon=3, capacity=None):
    if tasks is None:
        tasks = [PreventiveMaintenanceTask(
            task_id="PM-1", asset_id="A-1", equipment_category="oxygen_concentrator",
            required_skill="biomed", earliest_day_index=0, latest_day_index=horizon - 1,
            duration_hours=2.0, maintenance_cost_toman=5_000.0,
            downtime_opportunity_cost_per_hour_toman=100.0,
            failure_rate_per_1000_operating_hours=20.0,
            post_maintenance_failure_rate_multiplier=0.3,
            operating_hours_per_day=12.0,
            expected_corrective_repair_cost_per_failure_toman=25_000.0,
            expected_corrective_repair_downtime_hours=6.0,
            mandatory=True, source_note="Synthetic maintenance task.",
        )]
    if capacity is None:
        capacity = [4.0] * horizon
    return PreventiveMaintenanceScenario(
        scenario_id="SPARE-TEST", horizon_days=horizon, annual_discount_rate=0.0,
        data_provenance="synthetic", data_provenance_note="Synthetic fixture.", tasks=tasks,
        teams=[MaintenanceTeamCapacity(team_id="TEAM-1", skills=["biomed"],
                                       daily_capacity_hours=capacity, shift_start_hour=1.0)],
    )


def _spare_scenario(*, initial=0, safety=0, lead=1, horizon=3, optional=False,
                    part="FILTER-1", supplier_capacity=5, suppliers=True):
    task = _maintenance_scenario(horizon=horizon).tasks[0].model_copy(update={
        "mandatory": not optional,
        "deferral_penalty_toman": 0.0,
        "earliest_day_index": 0,
        "latest_day_index": horizon - 1,
    })
    maintenance = _maintenance_scenario([task], horizon=horizon)
    return SpareAwareMaintenanceScenario(
        maintenance_scenario=maintenance,
        part_requirements=[MaintenancePartRequirement(
            task_id="PM-1", part_id=part, location_id="DEPOT-1", quantity_units=1,
            source_note="One synthetic spare per service.",
        )],
        inventories=[SparePartInventory(
            part_id=part, location_id="DEPOT-1", initial_on_hand_units=initial,
            safety_stock_units=safety, holding_cost_per_unit_day_toman=10.0,
            source_note="Synthetic opening stock.",
        )],
        supplier_options=([SparePartSupplierOption(
            supplier_id="SUP-1", part_id=part, location_id="DEPOT-1",
            lead_time_days=lead, unit_cost_toman=1_000.0, fixed_order_cost_toman=250.0,
            minimum_order_quantity=1, maximum_order_quantity=5,
            supplier_daily_capacity_units=supplier_capacity,
            source_note="Synthetic supplier option.",
        )] if suppliers else []),
        data_provenance="synthetic", data_provenance_note="Synthetic fixture only.",
    )


def test_condition_hazard_multiplier_increases_above_warning_threshold():
    report = assess_asset_conditions(
        [_obs(score=0.8)], [_policy()], as_of=AS_OF,
        data_provenance="synthetic", data_provenance_note="Synthetic.",
    )
    row = report.assessments[0]
    assert row.status == "maintenance_due"
    assert row.hazard_multiplier == pytest.approx(2.6)
    assert row.condition_adjusted_failure_rate_per_1000_operating_hours == pytest.approx(52.0)


def test_condition_normal_score_has_no_hazard_uplift():
    row = assess_asset_conditions(
        [_obs(score=0.2)], [_policy()], as_of=AS_OF,
        data_provenance="synthetic", data_provenance_note="Synthetic.",
    ).assessments[0]
    assert row.status == "normal"
    assert row.hazard_multiplier == pytest.approx(1.0)
    assert row.condition_adjusted_failure_rate_per_1000_operating_hours == pytest.approx(20.0)


def test_condition_trend_reports_diagnostic_days_to_critical():
    observations = [
        _obs(days_ago=2, score=0.5, observation_id="O-OLD"),
        _obs(days_ago=0, score=0.7, observation_id="O-NEW"),
    ]
    row = assess_asset_conditions(
        observations, [_policy()], as_of=AS_OF,
        data_provenance="synthetic", data_provenance_note="Synthetic.",
    ).assessments[0]
    assert row.trend_slope_per_day == pytest.approx(0.1)
    assert row.days_to_critical_threshold == pytest.approx(2.0)
    assert any("not a calibrated remaining-useful-life" in warning for warning in row.warnings)


def test_stale_condition_evidence_is_unknown_and_does_not_emit_adjusted_rate():
    row = assess_asset_conditions(
        [_obs(days_ago=9)], [_policy(max_observation_age_days=7)], as_of=AS_OF,
        data_provenance="observed", data_provenance_note="Observed but stale.",
    ).assessments[0]
    assert row.status == "unknown"
    assert row.hazard_multiplier is None
    assert row.condition_adjusted_failure_rate_per_1000_operating_hours is None


def test_missing_condition_evidence_is_unknown_not_assumed_healthy():
    row = assess_asset_conditions(
        [], [_policy()], as_of=AS_OF,
        data_provenance="observed", data_provenance_note="Observed source with no reading.",
    ).assessments[0]
    assert row.status == "unknown"
    assert row.hazard_multiplier is None


def test_condition_policy_requires_ordered_thresholds():
    with pytest.raises(ValidationError, match="warning < maintenance_trigger"):
        _policy(warning_threshold=0.7, maintenance_trigger_threshold=0.6)


def test_condition_observations_reject_duplicate_ids_and_future_timestamps():
    duplicate = _obs(observation_id="SAME")
    with pytest.raises(ValueError, match="duplicate observation_id"):
        assess_asset_conditions(
            [duplicate, duplicate], [_policy()], as_of=AS_OF,
            data_provenance="synthetic", data_provenance_note="Synthetic.",
        )
    future = _obs(days_ago=-1)
    with pytest.raises(ValueError, match="later than as_of"):
        assess_asset_conditions(
            [future], [_policy()], as_of=AS_OF,
            data_provenance="synthetic", data_provenance_note="Synthetic.",
        )


def test_condition_adapter_requires_fresh_assessment_by_default():
    report = assess_asset_conditions(
        [_obs(days_ago=10)], [_policy()], as_of=AS_OF,
        data_provenance="synthetic", data_provenance_note="Synthetic.",
    )
    scenario = _maintenance_scenario()
    with pytest.raises(ValueError, match="missing or stale"):
        apply_condition_assessments_to_preventive_scenario(scenario, report)


def test_condition_adapter_can_explicitly_retain_baseline_for_stale_asset():
    report = assess_asset_conditions(
        [_obs(days_ago=10)], [_policy()], as_of=AS_OF,
        data_provenance="synthetic", data_provenance_note="Synthetic.",
    )
    scenario = _maintenance_scenario()
    adapted = apply_condition_assessments_to_preventive_scenario(
        scenario, report, require_current_condition=False,
    )
    assert adapted.tasks[0].failure_rate_per_1000_operating_hours == 20.0
    assert "retained baseline" in adapted.data_provenance_note


def _reliability_output():
    asset = AssetRegistryRecord(
        asset_id="A-1", equipment_category="oxygen_concentrator", model_name="OXY-1",
        channel="owned_listing", owner_id="PLATFORM", location_id="Z-1",
        acquired_at=datetime(2025, 1, 1, tzinfo=UTC),
        first_listed_at=datetime(2025, 1, 1, tzinfo=UTC), technical_status="verified_operational",
    )
    event = AssetServiceEventRecord(
        service_event_id="S-1", asset_id="A-1", service_type="repair",
        unavailable_from=datetime(2025, 2, 1, tzinfo=UTC),
        available_again_at=datetime(2025, 2, 1, 5, tzinfo=UTC), status="completed",
    )
    return estimate_asset_reliability(
        [asset], [event], observation_start=datetime(2025, 1, 1, tzinfo=UTC),
        observation_end_exclusive=datetime(2025, 3, 1, tzinfo=UTC),
        observation_timezone="UTC", data_provenance="observed",
        data_provenance_note="Observed-shaped test fixture.", source_hashes={"test": "a" * 64},
    )


def test_condition_adjustment_scales_per_asset_rates_and_poisson_interval():
    output = _reliability_output()
    condition = assess_asset_conditions(
        [_obs(score=0.8)], [_policy()], as_of=AS_OF,
        data_provenance="observed", data_provenance_note="Condition data.",
    )
    adjusted = apply_condition_assessments_to_reliability_output(output, condition)
    original = output.asset_estimates[0]
    changed = adjusted.asset_estimates[0]
    assert changed.failure_rate_per_1000_operating_hours == pytest.approx(original.failure_rate_per_1000_operating_hours * 2.6)
    assert changed.failure_rate_ci_upper_per_1000_hours == pytest.approx(original.failure_rate_ci_upper_per_1000_hours * 2.6)
    assert "condition_assessment" in adjusted.report.source_hashes
    assert "unadjusted pooled baseline" in adjusted.group_estimates[0].warnings[-1]


def test_condition_adjusted_reliability_can_feed_existing_simulation_adapter():
    output = _reliability_output()
    condition = assess_asset_conditions(
        [_obs(score=0.8)], [_policy()], as_of=AS_OF,
        data_provenance="observed", data_provenance_note="Condition evidence.",
    )
    adjusted = apply_condition_assessments_to_reliability_output(output, condition)
    policies = build_asset_reliability_policies(
        adjusted, repair_costs_toman={"A-1": 10_000},
        cost_bearers={"A-1": "platform"}, source_note="Analyst repair-cost assumption.",
    )
    assert policies[0].failure_rate_per_1000_operating_hours == pytest.approx(
        adjusted.asset_estimates[0].failure_rate_ci_upper_per_1000_hours
    )
    assert policies[0].policy_basis == "analyst_assumption"
    assert "condition-adjusted reliability input" in policies[0].source_note


def test_condition_adjusted_reliability_rejects_missing_assets_in_strict_mode():
    output = _reliability_output()
    condition = assess_asset_conditions(
        [], [_policy()], as_of=AS_OF,
        data_provenance="observed", data_provenance_note="No condition rows.",
    )
    with pytest.raises(ValueError, match="missing or stale"):
        apply_condition_assessments_to_reliability_output(output, condition)


def test_spare_planner_orders_before_arrival_and_schedules_after_receipt():
    plan = solve_spare_aware_maintenance(_spare_scenario(initial=0, safety=0, lead=1))
    assert plan.termination_status == "optimal"
    assert len(plan.purchase_orders) == 1
    order = plan.purchase_orders[0]
    task = plan.maintenance_plan.decisions[0]
    assert order.order_day_index == 0
    assert order.arrival_day_index == 1
    assert task.selected_day_index >= order.arrival_day_index
    projection = next(row for row in plan.inventory_projection if row.day_index == task.selected_day_index)
    assert projection.maintenance_consumption_units == 1
    assert projection.closing_units >= projection.safety_stock_units


def test_spare_planner_uses_opening_inventory_without_unneeded_purchase():
    plan = solve_spare_aware_maintenance(_spare_scenario(initial=1, safety=0, lead=1, suppliers=False))
    assert plan.termination_status == "optimal"
    assert plan.purchase_orders == []
    assert plan.maintenance_plan.planned_task_count == 1
    assert plan.ending_inventory_units["DEPOT-1::FILTER-1"] == 0


def test_spare_planner_preserves_safety_stock_by_replenishing_consumed_part():
    plan = solve_spare_aware_maintenance(_spare_scenario(initial=1, safety=1, lead=0, suppliers=True))
    assert plan.termination_status == "optimal"
    assert sum(order.quantity_units for order in plan.purchase_orders) == 1
    assert all(row.closing_units >= row.safety_stock_units for row in plan.inventory_projection)
    assert plan.ending_inventory_units["DEPOT-1::FILTER-1"] == 1


def test_spare_planner_is_infeasible_when_supplier_lead_time_exceeds_horizon():
    plan = solve_spare_aware_maintenance(_spare_scenario(initial=0, safety=0, lead=5, horizon=3))
    assert plan.termination_status == "infeasible"
    assert plan.maintenance_plan is None
    assert plan.purchase_orders == []


def test_supplier_daily_capacity_is_shared_across_multiple_part_options():
    maintenance = _maintenance_scenario([
        _maintenance_scenario(horizon=1).tasks[0].model_copy(update={"task_id": "PM-A", "asset_id": "A-A", "earliest_day_index": 0, "latest_day_index": 0}),
        _maintenance_scenario(horizon=1).tasks[0].model_copy(update={"task_id": "PM-B", "asset_id": "A-B", "earliest_day_index": 0, "latest_day_index": 0}),
    ], horizon=1, capacity=[4.0])
    scenario = SpareAwareMaintenanceScenario(
        maintenance_scenario=maintenance,
        part_requirements=[
            MaintenancePartRequirement(task_id="PM-A", part_id="P-A", location_id="D-1", quantity_units=1, source_note="Req A"),
            MaintenancePartRequirement(task_id="PM-B", part_id="P-B", location_id="D-1", quantity_units=1, source_note="Req B"),
        ],
        inventories=[
            SparePartInventory(part_id="P-A", location_id="D-1", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock A"),
            SparePartInventory(part_id="P-B", location_id="D-1", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock B"),
        ],
        supplier_options=[
            SparePartSupplierOption(supplier_id="SHARED-SUP", part_id="P-A", location_id="D-1", lead_time_days=0, unit_cost_toman=1, maximum_order_quantity=5, supplier_daily_capacity_units=1, source_note="Supplier A"),
            SparePartSupplierOption(supplier_id="SHARED-SUP", part_id="P-B", location_id="D-1", lead_time_days=0, unit_cost_toman=1, maximum_order_quantity=5, supplier_daily_capacity_units=1, source_note="Supplier B"),
        ], data_provenance="synthetic", data_provenance_note="Synthetic.",
    )
    plan = solve_spare_aware_maintenance(scenario)
    assert plan.termination_status == "infeasible"


def test_optional_task_can_be_deferred_when_parts_cannot_arrive():
    plan = solve_spare_aware_maintenance(_spare_scenario(initial=0, safety=0, lead=5, horizon=3, optional=True))
    assert plan.termination_status == "optimal"
    assert plan.maintenance_plan.deferred_task_count == 1
    assert plan.purchase_orders == []


def test_spare_scenario_rejects_missing_inventory_and_unknown_task_requirement():
    base = _maintenance_scenario()
    requirement = MaintenancePartRequirement(task_id="PM-1", part_id="P-1", location_id="D-1", quantity_units=1, source_note="Need part")
    with pytest.raises(ValidationError, match="no matching inventory"):
        SpareAwareMaintenanceScenario(
            maintenance_scenario=base, part_requirements=[requirement], inventories=[], supplier_options=[],
            data_provenance="synthetic", data_provenance_note="Synthetic.",
        )
    with pytest.raises(ValidationError, match="unknown maintenance tasks"):
        SpareAwareMaintenanceScenario(
            maintenance_scenario=base,
            part_requirements=[requirement.model_copy(update={"task_id": "UNKNOWN"})],
            inventories=[SparePartInventory(part_id="P-1", location_id="D-1", initial_on_hand_units=1, safety_stock_units=0, source_note="Stock")],
            supplier_options=[], data_provenance="synthetic", data_provenance_note="Synthetic.",
        )


def test_spare_scenario_rejects_inconsistent_supplier_daily_capacity():
    base = _maintenance_scenario()
    with pytest.raises(ValidationError, match="must be consistent"):
        SpareAwareMaintenanceScenario(
            maintenance_scenario=base, part_requirements=[], inventories=[
                SparePartInventory(part_id="P1", location_id="D", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock 1"),
                SparePartInventory(part_id="P2", location_id="D", initial_on_hand_units=0, safety_stock_units=0, source_note="Stock 2"),
            ],
            supplier_options=[
                SparePartSupplierOption(supplier_id="S", part_id="P1", location_id="D", lead_time_days=0, unit_cost_toman=1, maximum_order_quantity=3, supplier_daily_capacity_units=3, source_note="A"),
                SparePartSupplierOption(supplier_id="S", part_id="P2", location_id="D", lead_time_days=0, unit_cost_toman=1, maximum_order_quantity=3, supplier_daily_capacity_units=4, source_note="B"),
            ], data_provenance="synthetic", data_provenance_note="Synthetic.",
        )


def test_spare_plan_total_objective_reconciles_cost_components():
    plan = solve_spare_aware_maintenance(_spare_scenario(initial=0, safety=0, lead=1))
    assert plan.termination_status == "optimal"
    assert plan.objective_total_system_cost_npv_toman == pytest.approx(
        plan.maintenance_cost_npv_toman + plan.procurement_purchase_cost_npv_toman + plan.inventory_holding_cost_npv_toman
    )


def test_spare_plan_inventory_balance_reconciles_opening_receipts_consumption_and_closing():
    plan = solve_spare_aware_maintenance(_spare_scenario(initial=0, safety=0, lead=1))
    previous = 0
    for row in plan.inventory_projection:
        assert row.opening_units == previous
        assert row.closing_units == row.opening_units + row.receipts_units - row.maintenance_consumption_units
        previous = row.closing_units


def test_condition_cli_writes_condition_adjusted_preventive_scenario(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path
    from mepo.estimation.ingestion import write_records_csv

    observations_path = tmp_path / "condition_observations.csv"
    policies_path = tmp_path / "condition_policies.csv"
    maintenance_path = tmp_path / "maintenance_scenario.json"
    output_scenario = tmp_path / "condition_adjusted_scenario.json"
    write_records_csv(observations_path, [_obs(score=0.8)])
    write_records_csv(policies_path, [_policy()])
    maintenance_path.write_text(_maintenance_scenario().model_dump_json(indent=2), encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[1]
    env = dict(os.environ); env["PYTHONPATH"] = str(repo_root)
    completed = subprocess.run([
        sys.executable, "-m", "examples.economics.run_condition_assessment",
        "--observations", str(observations_path), "--policies", str(policies_path),
        "--as-of", AS_OF.isoformat(), "--provenance", "synthetic",
        "--provenance-note", "CLI synthetic integration fixture.",
        "--output-dir", str(tmp_path / "condition_out"),
        "--maintenance-scenario-input", str(maintenance_path),
        "--maintenance-scenario-output", str(output_scenario),
    ], cwd=repo_root, env=env, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    adjusted = PreventiveMaintenanceScenario.model_validate_json(output_scenario.read_text(encoding="utf-8"))
    assert adjusted.tasks[0].failure_rate_per_1000_operating_hours == pytest.approx(52.0)


def test_spare_planner_cli_round_trip_writes_orders_and_inventory(tmp_path):
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path
    from mepo.estimation.ingestion import write_records_csv

    scenario_path = tmp_path / "maintenance_scenario.json"
    scenario_path.write_text(_maintenance_scenario().model_dump_json(indent=2), encoding="utf-8")
    req_path = tmp_path / "part_requirements.csv"
    inventory_path = tmp_path / "inventory.csv"
    suppliers_path = tmp_path / "suppliers.csv"
    write_records_csv(req_path, [MaintenancePartRequirement(
        task_id="PM-1", part_id="FILTER-1", location_id="DEPOT-1", quantity_units=1,
        source_note="CLI test requirement.",
    )])
    write_records_csv(inventory_path, [SparePartInventory(
        part_id="FILTER-1", location_id="DEPOT-1", initial_on_hand_units=0,
        safety_stock_units=0, holding_cost_per_unit_day_toman=10.0, source_note="CLI test stock.",
    )])
    write_records_csv(suppliers_path, [SparePartSupplierOption(
        supplier_id="SUP-1", part_id="FILTER-1", location_id="DEPOT-1", lead_time_days=1,
        unit_cost_toman=1000.0, fixed_order_cost_toman=100.0, minimum_order_quantity=1,
        maximum_order_quantity=5, supplier_daily_capacity_units=5, source_note="CLI test supplier.",
    )])
    out_dir = tmp_path / "spare_out"
    repo_root = Path(__file__).resolve().parents[1]
    env = dict(os.environ); env["PYTHONPATH"] = str(repo_root)
    completed = subprocess.run([
        sys.executable, "-m", "examples.economics.run_spare_aware_maintenance_planner",
        "--maintenance-scenario", str(scenario_path), "--part-requirements", str(req_path),
        "--inventory", str(inventory_path), "--suppliers", str(suppliers_path),
        "--provenance", "synthetic", "--provenance-note", "CLI synthetic integration fixture.",
        "--output-dir", str(out_dir),
    ], cwd=repo_root, env=env, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    payload = json.loads((out_dir / "spare_aware_maintenance_plan.json").read_text(encoding="utf-8"))
    assert payload["termination_status"] == "optimal"
    assert payload["purchase_orders"][0]["arrival_day_index"] <= payload["maintenance_plan"]["decisions"][0]["selected_day_index"]
    assert (out_dir / "spare_inventory_projection.csv").exists()


def test_condition_spare_schemas_validate_model_payloads():
    import json
    from pathlib import Path
    from jsonschema import Draft202012Validator
    from mepo.economics.condition import AssetConditionAssessmentReport
    from mepo.economics.spares import SpareAwareMaintenancePlan

    root = Path(__file__).resolve().parents[1]
    schema_dir = root / "schemas" / "economics"
    for schema_path in [
        schema_dir / "asset_condition_observation.schema.json",
        schema_dir / "asset_condition_policy.schema.json",
        schema_dir / "asset_condition_assessment.schema.json",
        schema_dir / "asset_condition_assessment_report.schema.json",
        schema_dir / "maintenance_part_requirement.schema.json",
        schema_dir / "spare_part_inventory.schema.json",
        schema_dir / "spare_part_supplier_option.schema.json",
        schema_dir / "spare_aware_maintenance_scenario.schema.json",
        schema_dir / "spare_purchase_order_decision.schema.json",
        schema_dir / "spare_inventory_projection.schema.json",
        schema_dir / "spare_aware_maintenance_plan.schema.json",
    ]:
        assert schema_path.exists(), schema_path
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)


def test_condition_adjusted_reliability_cli_round_trip(tmp_path):
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path
    from mepo.estimation.ingestion import write_records_csv

    reliability = _reliability_output()
    condition = assess_asset_conditions(
        [_obs(score=0.8)], [_policy()], as_of=AS_OF,
        data_provenance="observed", data_provenance_note="Observed-shaped CLI fixture.",
    )
    report_path = tmp_path / "reliability_report.json"
    asset_path = tmp_path / "asset_estimates.csv"
    group_path = tmp_path / "group_estimates.csv"
    condition_path = tmp_path / "condition_report.json"
    report_path.write_text(reliability.report.model_dump_json(indent=2), encoding="utf-8")
    write_records_csv(asset_path, reliability.asset_estimates)
    write_records_csv(group_path, reliability.group_estimates)
    condition_path.write_text(condition.model_dump_json(indent=2), encoding="utf-8")
    out_dir = tmp_path / "adjusted_reliability"
    repo_root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root)
    completed = subprocess.run([
        sys.executable, "-m", "examples.simulation.build_condition_adjusted_reliability",
        "--reliability-report", str(report_path),
        "--asset-estimates", str(asset_path),
        "--group-estimates", str(group_path),
        "--condition-report", str(condition_path),
        "--output-dir", str(out_dir),
    ], cwd=repo_root, env=env, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    payload = json.loads((out_dir / "condition_adjusted_asset_reliability.json").read_text(encoding="utf-8"))
    assert payload["asset_estimates"][0]["failure_rate_per_1000_operating_hours"] == pytest.approx(
        reliability.asset_estimates[0].failure_rate_per_1000_operating_hours * 2.6
    )
    assert (out_dir / "asset_reliability_by_asset.csv").exists()
    assert (out_dir / "asset_reliability_by_group.csv").exists()
