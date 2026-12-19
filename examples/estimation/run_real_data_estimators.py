"""Run MEPO 0.4 baseline estimators on a validated de-identified P0 dataset."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.estimation.ingestion import write_records_csv
from mepo.estimation.pipeline import run_baseline_estimators


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--confidence-level", type=float, default=0.95)
    parser.add_argument("--duration-horizon-days", type=float, default=None)
    args = parser.parse_args()

    report, warnings = run_baseline_estimators(
        args.data_dir,
        args.metadata,
        confidence_level=args.confidence_level,
        duration_horizon_days=args.duration_horizon_days,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    payload = report.to_dict()
    (args.output_dir / "estimation_run.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    write_records_csv(args.output_dir / "monthly_demand_estimates.csv", report.demand_estimates)
    write_records_csv(args.output_dir / "rental_duration_estimates.csv", report.rental_duration_estimates)
    print(f"status=complete provenance={report.data_provenance}")
    print(f"requests={report.demand_request_records} rental_episodes={report.rental_episode_records}")
    print(f"demand_groups={len(report.demand_estimates)} duration_groups={len(report.rental_duration_estimates)}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    print(f"output={args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
