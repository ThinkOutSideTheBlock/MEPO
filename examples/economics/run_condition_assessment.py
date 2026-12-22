"""Assess normalized asset-condition observations and emit condition-adjusted rates."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

from mepo.economics.condition import (
    AssetConditionObservation, AssetConditionPolicy, AssetConditionAssessment, assess_asset_conditions,
    apply_condition_assessments_to_preventive_scenario,
)
from mepo.estimation.ingestion import read_validated_csv


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", required=True, type=Path)
    parser.add_argument("--policies", required=True, type=Path)
    parser.add_argument("--as-of", required=True, help="Timezone-aware ISO-8601 timestamp")
    parser.add_argument("--provenance", required=True, choices=["observed", "synthetic", "mixed"])
    parser.add_argument("--provenance-note", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--maintenance-scenario-input", type=Path, help="Optional MEPO 0.21 task/team scenario JSON")
    parser.add_argument("--maintenance-scenario-output", type=Path, help="Write condition-adjusted maintenance scenario JSON")
    parser.add_argument("--allow-baseline-for-missing-condition", action="store_true", help="Explicitly retain baseline rate for missing/stale assets")
    args = parser.parse_args()
    observations = read_validated_csv(args.observations, AssetConditionObservation)
    policies = read_validated_csv(args.policies, AssetConditionPolicy)
    as_of = datetime.fromisoformat(args.as_of.replace("Z", "+00:00"))
    report = assess_asset_conditions(
        observations, policies, as_of=as_of, data_provenance=args.provenance,
        data_provenance_note=args.provenance_note,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "asset_condition_assessment_report.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8",
    )
    rows = [row.model_dump(mode="json") for row in report.assessments]
    fields = list(AssetConditionAssessment.model_fields)
    with (args.output_dir / "asset_condition_assessments.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            row["warnings"] = json.dumps(row.get("warnings", []), ensure_ascii=False)
            writer.writerow(row)
    if bool(args.maintenance_scenario_input) != bool(args.maintenance_scenario_output):
        parser.error("--maintenance-scenario-input and --maintenance-scenario-output must be supplied together")
    if args.maintenance_scenario_input and args.maintenance_scenario_output:
        from mepo.economics.preventive import PreventiveMaintenanceScenario
        base = PreventiveMaintenanceScenario.model_validate_json(
            args.maintenance_scenario_input.read_text(encoding="utf-8")
        )
        adjusted = apply_condition_assessments_to_preventive_scenario(
            base, report, require_current_condition=not args.allow_baseline_for_missing_condition,
        )
        args.maintenance_scenario_output.parent.mkdir(parents=True, exist_ok=True)
        args.maintenance_scenario_output.write_text(adjusted.model_dump_json(indent=2), encoding="utf-8")
    print(f"Assets assessed={report.assessed_count}; unknown/stale={report.unknown_count}")
    print(f"Wrote {args.output_dir}")


if __name__ == "__main__":
    main()
