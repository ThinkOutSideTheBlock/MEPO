"""Apply condition-index hazard multipliers to a 0.19 asset reliability report."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.economics.condition import (
    AssetConditionAssessmentReport, apply_condition_assessments_to_reliability_output,
)
from mepo.economics.reliability import (
    AssetReliabilityEstimate, AssetReliabilityOutput, AssetReliabilityRunReport,
    ReliabilityGroupEstimate,
)
from mepo.estimation.ingestion import read_validated_csv


def _write_models_csv(path: Path, rows, model_type) -> None:
    fields = list(model_type.model_fields)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            payload = row.model_dump(mode="json")
            for field, value in list(payload.items()):
                if isinstance(value, (list, dict)):
                    payload[field] = json.dumps(value, ensure_ascii=False)
                elif value is None:
                    payload[field] = ""
            writer.writerow(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reliability-report", required=True, type=Path)
    parser.add_argument("--asset-estimates", required=True, type=Path)
    parser.add_argument("--group-estimates", required=True, type=Path)
    parser.add_argument("--condition-report", required=True, type=Path)
    parser.add_argument("--allow-baseline-for-missing-condition", action="store_true")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    base = AssetReliabilityOutput(
        report=AssetReliabilityRunReport.model_validate_json(args.reliability_report.read_text(encoding="utf-8")),
        asset_estimates=read_validated_csv(args.asset_estimates, AssetReliabilityEstimate),
        group_estimates=read_validated_csv(args.group_estimates, ReliabilityGroupEstimate),
    )
    condition = AssetConditionAssessmentReport.model_validate_json(
        args.condition_report.read_text(encoding="utf-8")
    )
    adjusted = apply_condition_assessments_to_reliability_output(
        base, condition,
        require_current_condition=not args.allow_baseline_for_missing_condition,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "condition_adjusted_asset_reliability.json").write_text(
        adjusted.model_dump_json(indent=2), encoding="utf-8",
    )
    (args.output_dir / "asset_reliability_report.json").write_text(
        adjusted.report.model_dump_json(indent=2), encoding="utf-8",
    )
    _write_models_csv(args.output_dir / "asset_reliability_by_asset.csv", adjusted.asset_estimates, AssetReliabilityEstimate)
    _write_models_csv(args.output_dir / "asset_reliability_by_group.csv", adjusted.group_estimates, ReliabilityGroupEstimate)
    print(f"Condition-adjusted per-asset reliability estimates={len(adjusted.asset_estimates)}")
    print(f"Provenance={adjusted.report.data_provenance}; condition hash={condition.input_hash}")
    print(f"Wrote {args.output_dir}")


if __name__ == "__main__":
    main()
