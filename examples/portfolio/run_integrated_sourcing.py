"""Run an analyst-prepared MEPO 0.7 integrated sourcing scenario."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.economics.stochastic_sourcing import IntegratedSourcingScenario, solve_integrated_sourcing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Canonical integrated_sourcing_scenario.json")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--time-limit-seconds", type=float, default=30.0)
    parser.add_argument("--mip-rel-gap", type=float, default=0.0)
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    model = IntegratedSourcingScenario.model_validate(payload)
    plan = solve_integrated_sourcing(
        model, time_limit_seconds=args.time_limit_seconds, mip_rel_gap=args.mip_rel_gap
    )
    result = plan.to_dict()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "integrated_sourcing_plan.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    if result["state_outcomes"]:
        with (args.output_dir / "state_outcomes.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(result["state_outcomes"][0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(result["state_outcomes"])
    if result["segment_decisions"]:
        with (args.output_dir / "segment_decisions.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(result["segment_decisions"][0]), lineterminator="\n")
            writer.writeheader(); writer.writerows(result["segment_decisions"])
    print(json.dumps({
        "status": result["status"],
        "risk_adjusted_objective_toman": result["risk_adjusted_objective_toman"],
        "expected_npv_toman": result["expected_npv_toman"],
        "cvar_shortfall_toman": result["cvar_shortfall_toman"],
        "incremental_expected_npv_from_purchases_toman": result["incremental_expected_npv_from_purchases_toman"],
        "input_hash": result["run_metadata"]["input_hash"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
