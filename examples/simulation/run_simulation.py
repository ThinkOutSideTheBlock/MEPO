"""Run a MEPO 0.12 discrete-event simulation from a JSON config."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.simulation.contracts import EventSimulationConfig
from mepo.simulation.engine import run_simulation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--replications", type=int, default=100)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--capture-event-log", action="store_true")
    args = parser.parse_args()

    raw = json.loads(args.input.read_text(encoding="utf-8"))
    model = EventSimulationConfig.model_validate(raw)
    report = run_simulation(
        model, replications=args.replications, seed=args.seed,
        capture_event_log=args.capture_event_log,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "simulation_report.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    with (args.output_dir / "aggregate_metrics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["metric", "mean", "standard_deviation", "p05", "median", "p95"])
        for name, summary in sorted(report.aggregate_metrics.items()):
            writer.writerow([name, summary.mean, summary.standard_deviation,
                             summary.p05, summary.median, summary.p95])
    with (args.output_dir / "per_listing_aggregates.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(report.per_listing_aggregates[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(report.per_listing_aggregates)
    with (args.output_dir / "per_asset_aggregates.csv").open("w", newline="", encoding="utf-8") as stream:
        if report.per_asset_aggregates:
            writer = csv.DictWriter(
                stream, fieldnames=list(report.per_asset_aggregates[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(report.per_asset_aggregates)
        else:
            stream.write("asset_id\n")
    with (args.output_dir / "temporal_arrival_profiles.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["profile_type", "period_index", "occurrences_in_horizon", "mean", "standard_deviation", "p05", "median", "p95"])
        for index, summary in enumerate(report.hourly_arrival_aggregates):
            writer.writerow(["mean_arrivals_per_day_by_hour", index, report.horizon_days, summary.mean, summary.standard_deviation,
                             summary.p05, summary.median, summary.p95])
        for index, summary in enumerate(report.weekday_arrival_aggregates):
            writer.writerow(["mean_arrivals_per_weekday_occurrence", index, report.weekday_occurrence_counts[index], summary.mean, summary.standard_deviation,
                             summary.p05, summary.median, summary.p95])
    with (args.output_dir / "replications.csv").open("w", newline="", encoding="utf-8") as stream:
        metric_names = sorted(report.replication_results[0].metrics)
        writer = csv.DictWriter(stream, fieldnames=["replication_index", "seed", *metric_names], lineterminator="\n")
        writer.writeheader()
        for row in report.replication_results:
            writer.writerow({"replication_index": row.replication_index, "seed": row.seed, **row.metrics})
    print(f"Scenario={report.scenario_id}; policy={report.policy_id}; replications={report.replications}")
    print(f"Input SHA-256={report.input_sha256}")
    print(f"Mean delivered={report.aggregate_metrics['deliveries_completed'].mean:.2f}")
    print(f"Mean contribution (Toman)={report.aggregate_metrics['platform_contribution_toman'].mean:,.0f}")
    print(f"Wrote outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
