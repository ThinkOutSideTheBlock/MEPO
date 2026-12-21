"""Run the MEPO 0.20 reliability-aware operational simulation demo.

All scenario inputs are synthetic software fixtures. They are not observed
failure forecasts, service-level commitments, repair costs or market evidence.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from mepo.simulation.contracts import EventSimulationConfig
from mepo.simulation.engine import run_simulation

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICIES = ROOT / "outputs/0.20/reliability_aware_demo/asset_reliability_policies_from_0_19.json"


def build_demo_config(policies_path: Path = DEFAULT_POLICIES) -> EventSimulationConfig:
    policies = json.loads(policies_path.read_text(encoding="utf-8"))
    payload = {
        "scenario_id": "synthetic_reliability_aware_operational_twin_0_20",
        "policy_id": "reliability_enabled",
        "horizon_days": 10,
        "seed": 20261222,
        "simulation_start_date": "2026-01-05",
        "annual_discount_rate": 0.25,
        "payment_processor_fee_rate": 0.008,
        "data_provenance": "synthetic",
        "data_provenance_note": (
            "Fully synthetic MEPO 0.20 reliability-aware simulation fixture. "
            "Failure rates originate from the synthetic MEPO 0.19 example; repair costs, "
            "third-party owner mapping, response delay and post-repair checks are synthetic analyst inputs."
        ),
        "max_generated_requests": 25000,
        "segments": [
            {
                "segment_id": "oxygen_tehran",
                "equipment_category": "oxygen_concentrator",
                "service_zone_id": "tehran-central",
                "timezone_name": "Asia/Tehran",
                "arrivals_per_day": 5.0,
                "booking_lead_time_hours": 2.0,
                "supplier_response_cutoff_hours": 0.5,
                "no_purchase_probability": 0.0,
                "listing_choices": [{"listing_id": "OWN-OXY-01", "probability": 1.0}],
                "customer_cancel_probability": 0.03,
                "rental_duration_mean_days": 0.6,
                "rental_duration_cv": 0.12,
                "extension_probability": 0.0,
                "extension_days_min": 1,
                "extension_days_max": 1,
                "customer_service_tolerance_hours": 1.5,
                "start_weekday_index": 0,
            },
            {
                "segment_id": "wheelchair_tehran",
                "equipment_category": "wheelchair",
                "service_zone_id": "tehran-central",
                "timezone_name": "Asia/Tehran",
                "arrivals_per_day": 3.0,
                "booking_lead_time_hours": 2.0,
                "supplier_response_cutoff_hours": 0.5,
                "no_purchase_probability": 0.0,
                "listing_choices": [{"listing_id": "3P-WC-01", "probability": 1.0}],
                "customer_cancel_probability": 0.03,
                "rental_duration_mean_days": 0.6,
                "rental_duration_cv": 0.12,
                "extension_probability": 0.0,
                "extension_days_min": 1,
                "extension_days_max": 1,
                "customer_service_tolerance_hours": 1.5,
                "start_weekday_index": 0,
            },
        ],
        "listings": [
            {
                "listing_id": "OWN-OXY-01",
                "segment_id": "oxygen_tehran",
                "channel": "owned_listing",
                "owner_id": None,
                "capacity_units": 2,
                "physical_asset_ids": ["OXY-A1", "OXY-A2"],
                "rental_amount_per_rental_toman": 450000.0,
                "delivery_fee_collected_toman": 50000.0,
                "logistics_cost_per_rental_toman": 30000.0,
                "platform_service_cost_per_rental_toman": 25000.0,
                "expected_risk_cost_per_rental_toman": 10000.0,
                "commission_rate": 0.0,
                "delivery_delay_min_hours": 0.1,
                "delivery_delay_mode_hours": 0.2,
                "delivery_delay_max_hours": 0.4,
                "cleaning_hours": 1.0,
                "maintenance_probability": 0.0,
                "maintenance_downtime_min_hours": 0.0,
                "maintenance_downtime_max_hours": 0.0,
            },
            {
                "listing_id": "3P-WC-01",
                "segment_id": "wheelchair_tehran",
                "channel": "third_party_listing",
                "owner_id": "OWNER-7",
                "capacity_units": 1,
                "physical_asset_ids": ["WC-B1"],
                "rental_amount_per_rental_toman": 250000.0,
                "delivery_fee_collected_toman": 40000.0,
                "logistics_cost_per_rental_toman": 25000.0,
                "platform_service_cost_per_rental_toman": 18000.0,
                "expected_risk_cost_per_rental_toman": 8000.0,
                "commission_rate": 0.18,
                "delivery_delay_min_hours": 0.0,
                "delivery_delay_mode_hours": 0.0,
                "delivery_delay_max_hours": 0.0,
                "cleaning_hours": 1.0,
                "maintenance_probability": 0.0,
                "maintenance_downtime_min_hours": 0.0,
                "maintenance_downtime_max_hours": 0.0,
            },
        ],
        "supplier_policies": [
            {
                "owner_id": "OWNER-7",
                "shared_capacity_units": 1,
                "response_probability": 1.0,
                "response_latency_min_hours": 0.0,
                "response_latency_mode_hours": 0.0,
                "response_latency_max_hours": 0.0,
                "acceptance_probability_given_response": 1.0,
                "fulfilment_probability_given_acceptance": 1.0,
                "delivery_delay_min_hours": 0.0,
                "delivery_delay_mode_hours": 0.0,
                "delivery_delay_max_hours": 0.0,
            }
        ],
        "asset_reliability_policies": policies,
    }
    return EventSimulationConfig.model_validate(payload)


def _write_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("\n", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    output_dir = ROOT / "outputs/0.20/reliability_aware_demo"
    output_dir.mkdir(parents=True, exist_ok=True)
    model = build_demo_config()
    model_path = output_dir / "reliability_aware_scenario.json"
    model_path.write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")

    reliability = run_simulation(model, replications=40, seed=20261222)
    baseline_model = model.model_copy(update={"asset_reliability_policies": [], "policy_id": "failure_disabled_control"})
    baseline = run_simulation(baseline_model, replications=40, seed=20261222)
    (output_dir / "reliability_aware_report.json").write_text(
        reliability.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "no_failure_control_report.json").write_text(
        baseline.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    # Find a reproducible one-replication trace with at least one failure event.
    trace_seed = None
    trace_report = None
    for candidate_seed in range(20261222, 20261272):
        candidate = run_simulation(model, replications=1, seed=candidate_seed, capture_event_log=True)
        if candidate.replication_results[0].metrics["asset_failure_events"] > 0:
            trace_seed, trace_report = candidate_seed, candidate
            break
    if trace_report is None:
        raise RuntimeError("no failure event appeared in the documented 50-seed trace search")
    (output_dir / "event_trace.json").write_text(
        json.dumps({
            "seed": trace_seed,
            "data_provenance": "synthetic",
            "event_log": trace_report.replication_results[0].event_log,
            "metrics": trace_report.replication_results[0].metrics,
            "per_asset": trace_report.replication_results[0].per_asset,
        }, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    metric_names = [
        "deliveries_completed", "asset_failure_events", "asset_repairs_completed",
        "asset_repairs_ongoing_at_horizon", "asset_repair_downtime_hours",
        "rental_service_interruption_hours", "asset_repair_cost_toman",
        "platform_borne_asset_repair_cost_toman", "owner_borne_asset_repair_cost_toman",
        "platform_contribution_toman", "platform_contribution_after_platform_repair_cost_toman",
    ]
    comparison_rows = []
    for policy_id, report in [("reliability_enabled", reliability), ("failure_disabled_control", baseline)]:
        row = {"policy_id": policy_id}
        for name in metric_names:
            row[f"{name}_mean"] = report.aggregate_metrics[name].mean
            row[f"{name}_p05"] = report.aggregate_metrics[name].p05
            row[f"{name}_p95"] = report.aggregate_metrics[name].p95
        comparison_rows.append(row)
    _write_rows(output_dir / "policy_comparison.csv", comparison_rows)
    _write_rows(output_dir / "per_asset_aggregates.csv", reliability.per_asset_aggregates)

    policy_hash = hashlib.sha256(DEFAULT_POLICIES.read_bytes()).hexdigest()
    scenario_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()
    manifest = {
        "experiment": "mepo_0_20_reliability_aware_operational_simulation",
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic MEPO 0.19 reliability example plus explicit synthetic analyst cost/response assumptions.",
        "replications": 40,
        "base_seed": 20261222,
        "trace_seed": trace_seed,
        "reliability_policy_source_sha256": policy_hash,
        "scenario_sha256": scenario_hash,
        "model_version": reliability.model_version,
    }
    (output_dir / "experiment_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    metrics = reliability.aggregate_metrics
    baseline_metrics = baseline.aggregate_metrics
    lines = [
        "# MEPO 0.20 — Reliability-Aware Operational Simulation",
        "",
        "**Provenance:** fully synthetic software-validation experiment; not observed equipment reliability or operating evidence.",
        "**Replications:** 40 per policy with the same base seed and independent keyed failure streams.",
        "**Failure model:** constant-rate exponential hazard per 1,000 operating rental hours; no idle failures, ageing or degradation.",
        "**Repair:** triangular response delay + triangular repair duration + post-repair check; recurrent events allowed after repair.",
        "**Customer/listing rule:** a failure does not substitute another Listing or asset; interruptions are measured against the originally selected physical asset.",
        "",
        "| Metric | Reliability enabled (mean) | Failure disabled (mean) |",
        "|---|---:|---:|",
    ]
    for name in metric_names:
        lines.append(f"| {name} | {metrics[name].mean:,.3f} | {baseline_metrics[name].mean:,.3f} |")
    lines += [
        "", "## Interpretation limits", "",
        "- A missing reliability policy means no simulated failure event, not an estimated zero failure rate.",
        "- Repair costs are reported separately by cost bearer; platform contribution after platform-borne repair cost is a management metric, not statutory profit.",
        "- The simulator does not model customer compensation, refunds, replacement equipment, insurance recovery, repair crew routing, spare-parts inventory or correlated/common-cause failures.",
        "- The 0.19 synthetic estimator fixture is used only to exercise the estimator-to-simulator adapter. The cost, response-delay and post-repair-check inputs are synthetic assumptions.",
        "- The event trace is selected by a deterministic 50-seed search and its exact seed is in the manifest.",
    ]
    (output_dir / "reliability_aware_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Replications per policy: {reliability.replications}")
    print(f"Mean failure events: {metrics['asset_failure_events'].mean:.3f}")
    print(f"Mean interruption hours: {metrics['rental_service_interruption_hours'].mean:.3f}")
    print(f"Mean repair cost: {metrics['asset_repair_cost_toman'].mean:,.0f} Toman")
    print(f"Trace seed: {trace_seed}")
    print(f"Outputs: {output_dir}")


if __name__ == "__main__":
    main()
