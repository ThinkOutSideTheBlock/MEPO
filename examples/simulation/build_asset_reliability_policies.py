"""Build MEPO 0.20 per-asset simulation policies from MEPO 0.19 reliability outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.economics.reliability import (
    AssetReliabilityEstimate, AssetReliabilityOutput, AssetReliabilityRunReport,
)
from mepo.simulation.contracts import ReliabilityPolicyEconomicsInput
from mepo.estimation.ingestion import read_validated_csv
from mepo.simulation.reliability import build_asset_reliability_policies


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reliability-report", required=True, type=Path)
    parser.add_argument("--asset-estimates", required=True, type=Path)
    parser.add_argument("--policy-economics", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--rate-basis", choices=["point_estimate", "upper_confidence_bound"],
        default="upper_confidence_bound",
    )
    parser.add_argument(
        "--repair-duration-statistic", choices=["mean", "median", "p90"],
        default="mean",
    )
    args = parser.parse_args()

    report = AssetReliabilityRunReport.model_validate_json(
        args.reliability_report.read_text(encoding="utf-8")
    )
    estimates = read_validated_csv(args.asset_estimates, AssetReliabilityEstimate)
    output = AssetReliabilityOutput(
        report=report,
        asset_estimates=estimates,
        group_estimates=[],
    )
    economics = ReliabilityPolicyEconomicsInput.model_validate_json(
        args.policy_economics.read_text(encoding="utf-8")
    )
    policies = build_asset_reliability_policies(
        output,
        repair_costs_toman=economics.repair_costs_toman,
        cost_bearers=economics.cost_bearers,
        owner_ids=economics.owner_ids,
        repair_duration_overrides_hours=economics.repair_duration_overrides_hours,
        response_delay_by_asset_hours=economics.response_delay_by_asset_hours,
        post_repair_check_hours_by_asset=economics.post_repair_check_hours_by_asset,
        source_note=economics.source_note,
        rate_basis=args.rate_basis,
        repair_duration_statistic=args.repair_duration_statistic,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps([item.model_dump(mode="json") for item in policies], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Built {len(policies)} asset reliability policies from {len(estimates)} per-asset estimates")
    print(f"Rate basis={args.rate_basis}; repair duration={args.repair_duration_statistic}")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
