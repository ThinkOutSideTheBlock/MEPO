"""Run a synthetic reliability estimation and repair/replace decision demo."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from mepo.economics.maintenance import (
    MaintenanceAlternative, MaintenanceDecisionScenario,
    continue_alternative_from_reliability_estimate, evaluate_maintenance_decisions,
)
from mepo.economics.reliability import estimate_asset_reliability
from mepo.estimation.contracts import (
    AssetRegistryRecord, AssetServiceEventRecord, ObservationMetadataRecord,
)
from mepo.estimation.ingestion import write_records_csv
from examples.economics.run_asset_reliability_estimator import run_estimator
from examples.economics.run_maintenance_decisions import run_decision_analysis

UTC = timezone.utc
ROOT = Path(__file__).resolve().parents[2]


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def build_inputs():
    registry = [
        AssetRegistryRecord.model_validate({
            "asset_id": "OXY-A1", "equipment_category": "oxygen_concentrator",
            "model_name": "OXY-MODEL-A", "channel": "owned_listing", "owner_id": "PLATFORM",
            "location_id": "ZONE-A", "acquired_at": _dt("2025-02-01T00:00:00Z"),
            "purchase_cost_toman": 1_600_000, "useful_life_months": 60,
            "residual_value_toman": 180_000, "vehicle_load_units": 1,
            "technical_status": "verified_operational", "first_listed_at": _dt("2025-03-01T00:00:00Z"),
        }),
        AssetRegistryRecord.model_validate({
            "asset_id": "OXY-A2", "equipment_category": "oxygen_concentrator",
            "model_name": "OXY-MODEL-A", "channel": "owned_listing", "owner_id": "PLATFORM",
            "location_id": "ZONE-A", "acquired_at": _dt("2025-08-01T00:00:00Z"),
            "purchase_cost_toman": 1_550_000, "useful_life_months": 60,
            "residual_value_toman": 150_000, "vehicle_load_units": 1,
            "technical_status": "verified_operational",
        }),
        AssetRegistryRecord.model_validate({
            "asset_id": "WC-B1", "equipment_category": "wheelchair",
            "model_name": "WC-MODEL-B", "channel": "third_party_listing", "owner_id": "OWNER-7",
            "location_id": "ZONE-B", "first_listed_at": _dt("2026-01-01T00:00:00Z"),
            "technical_status": "verified_operational",
        }),
    ]
    events = [
        AssetServiceEventRecord.model_validate({
            "service_event_id": "SVC-OXY-001", "asset_id": "OXY-A1", "service_type": "repair",
            "unavailable_from": _dt("2026-02-01T08:00:00Z"),
            "available_again_at": _dt("2026-02-01T12:00:00Z"), "status": "completed",
            "issue_category": "compressor", "note": "Synthetic repair event",
        }),
        AssetServiceEventRecord.model_validate({
            "service_event_id": "SVC-OXY-002", "asset_id": "OXY-A1", "service_type": "preventive_maintenance",
            "unavailable_from": _dt("2026-03-15T08:00:00Z"),
            "available_again_at": _dt("2026-03-15T11:00:00Z"), "status": "completed",
            "note": "Synthetic preventive service event",
        }),
        AssetServiceEventRecord.model_validate({
            "service_event_id": "SVC-OXY-003", "asset_id": "OXY-A1", "service_type": "repair",
            "unavailable_from": _dt("2026-05-10T08:00:00Z"),
            "available_again_at": _dt("2026-05-10T14:00:00Z"), "status": "completed",
            "issue_category": "cooling_fan", "note": "Synthetic repair event",
        }),
        AssetServiceEventRecord.model_validate({
            "service_event_id": "SVC-OXY-004", "asset_id": "OXY-A2", "service_type": "repair",
            "unavailable_from": _dt("2026-04-01T09:00:00Z"),
            "available_again_at": _dt("2026-04-01T14:00:00Z"), "status": "completed",
            "issue_category": "power_supply", "note": "Synthetic repair event",
        }),
        AssetServiceEventRecord.model_validate({
            "service_event_id": "SVC-WC-001", "asset_id": "WC-B1", "service_type": "repair",
            "unavailable_from": _dt("2026-06-20T08:00:00Z"),
            "available_again_at": _dt("2026-06-20T16:00:00Z"), "status": "completed",
            "issue_category": "wheel_lock", "note": "Synthetic repair event",
        }),
    ]
    return registry, events


def run_demo(output_dir: str | Path | None = None):
    out = Path(output_dir) if output_dir else ROOT / "outputs" / "0.19" / "reliability_maintenance"
    out.mkdir(parents=True, exist_ok=True)
    registry, events = build_inputs()
    registry_path = out / "asset_registry_synthetic.csv"
    events_path = out / "asset_service_events_synthetic.csv"
    metadata_path = out / "observation_metadata_synthetic.json"
    write_records_csv(registry_path, registry)
    write_records_csv(events_path, events)
    observation_metadata = ObservationMetadataRecord.model_validate({
        "dataset_id": "synthetic-asset-service-history-0.19",
        "data_provenance": "synthetic",
        "source_system": "MEPO synthetic reliability demonstration",
        "extraction_timestamp": _dt("2026-07-02T00:00:00Z"),
        "observation_start": "2026-01-01",
        "observation_end_exclusive": "2026-07-01",
        "timezone": "UTC",
        "currency": "TOMAN",
        "coverage_notes": "Complete synthetic six-month service-history fixture; not observed operational data.",
        "known_missing_periods": [],
        "transformation_notes": ["Generated deterministically for software validation."],
        "prepared_by_role": "synthetic_fixture_generator",
        "contains_direct_personal_identifiers": False,
    })
    metadata_path.write_text(
        json.dumps(observation_metadata.model_dump(mode="json"), indent=2) + "\n",
        encoding="utf-8",
    )
    reliability = estimate_asset_reliability(
        registry, events,
        observation_start=_dt("2026-01-01T00:00:00Z"),
        observation_end_exclusive=_dt("2026-07-01T00:00:00Z"),
        observation_timezone="UTC",
        confidence_level=0.95,
        data_provenance="synthetic",
        data_provenance_note="Synthetic demonstration only; generated for software tests, not observed equipment reliability.",
        source_hashes={
            "asset_registry": hashlib.sha256(registry_path.read_bytes()).hexdigest(),
            "asset_service_events": hashlib.sha256(events_path.read_bytes()).hexdigest(),
        },
    )
    (out / "asset_reliability_report.json").write_text(
        json.dumps(reliability.report.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8"
    )
    write_records_csv(out / "asset_reliability_by_asset.csv", reliability.asset_estimates)
    write_records_csv(out / "asset_reliability_by_group.csv", reliability.group_estimates)

    baseline_estimate = next(item for item in reliability.asset_estimates if item.asset_id == "OXY-A1")
    baseline = continue_alternative_from_reliability_estimate(
        "OXY-A1", "continue-current", baseline_estimate,
        expected_repair_cost_per_failure_toman=1_200_000,
        downtime_opportunity_cost_per_hour_toman=10_000,
        analyst_assumption_note="Synthetic cost assumptions for illustration only; repair cost is not inferred from failure rate.",
        failure_rate_basis="point_estimate",
        terminal_residual_value_toman=180_000,
    )
    options = [
        baseline,
        MaintenanceAlternative(
            asset_id="OXY-A1", option_id="repair-current", action_kind="repair",
            upfront_action_cost_toman=200_000, scheduled_downtime_hours=3,
            failure_rate_per_1000_operating_hours=float(baseline_estimate.failure_rate_per_1000_operating_hours) * 0.25,
            expected_repair_cost_per_failure_toman=350_000, expected_repair_duration_hours=3,
            downtime_opportunity_cost_per_hour_toman=10_000,
            terminal_residual_value_toman=180_000,
            analyst_assumption_note="Hypothetical post-repair failure rate; analyst scenario assumption, not an estimated causal repair effect.",
        ),
        MaintenanceAlternative(
            asset_id="OXY-A1", option_id="replace-current", action_kind="replace",
            replacement_capex_toman=2_400_000, scheduled_downtime_hours=6,
            failure_rate_per_1000_operating_hours=float(baseline_estimate.failure_rate_per_1000_operating_hours) * 0.10,
            expected_repair_cost_per_failure_toman=250_000, expected_repair_duration_hours=2,
            downtime_opportunity_cost_per_hour_toman=10_000,
            terminal_disposal_cost_toman=50_000, terminal_residual_value_toman=450_000,
            analyst_assumption_note="Hypothetical new-unit reliability and residual-value assumptions; require quote/warranty evidence before real use.",
        ),
    ]
    scenario = MaintenanceDecisionScenario.model_validate({
        "scenario_id": "synthetic_maintenance_decision_0_19",
        "horizon_months": 24,
        "monthly_required_operating_hours": 100.0,
        "annual_discount_rate": 0.25,
        "minimum_expected_availability_fraction": 0.95,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic maintenance options and cost assumptions; not a real repair, replacement or procurement recommendation.",
        "alternatives": options,
    })
    decision = evaluate_maintenance_decisions(scenario)
    options_path = out / "maintenance_options_synthetic.csv"
    decision_metadata_path = out / "maintenance_decision_metadata_synthetic.json"
    write_records_csv(options_path, options)
    decision_metadata_path.write_text(
        json.dumps(scenario.model_dump(exclude={"alternatives"}, mode="json"), indent=2) + "\n",
        encoding="utf-8",
    )
    (out / "maintenance_decision_report.json").write_text(
        json.dumps(decision.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8"
    )
    evaluations = [item for row in decision.decisions for item in row.option_evaluations]
    write_records_csv(out / "maintenance_option_evaluations.csv", evaluations)
    print(f"Reliability estimates: {len(reliability.asset_estimates)} assets; groups={len(reliability.group_estimates)}")
    # Exercise the public CSV/JSON command-line entry points using the same
    # explicitly synthetic fixture files, and retain their outputs separately.
    run_estimator(
        registry_path, events_path, metadata_path, out / "reliability_cli",
        confidence_level=0.95,
    )
    run_decision_analysis(
        decision_metadata_path, options_path, out / "maintenance_cli",
    )
    for row in decision.decisions:
        print(f"{row.asset_id}: recommended={row.recommended_action_kind}; option={row.recommended_option_id}")
    print(f"Outputs: {out}")
    return reliability, decision


if __name__ == "__main__":
    run_demo()
