"""Compare explicit continue, repair and replace alternatives for each asset."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.economics.maintenance import (
    MaintenanceAlternative, MaintenanceDecisionScenario, evaluate_maintenance_decisions,
)
from mepo.estimation.ingestion import write_records_csv


def _read_option_rows(path: Path) -> list[MaintenanceAlternative]:
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        expected = set(MaintenanceAlternative.model_fields)
        if not reader.fieldnames or set(reader.fieldnames) != expected or len(reader.fieldnames) != len(expected):
            raise ValueError(
                f"maintenance options CSV columns must exactly match: {sorted(expected)}; "
                f"observed={reader.fieldnames}"
            )
        for line_number, row in enumerate(reader, start=2):
            payload = {
                key: value for key, value in row.items()
                if value != "" or MaintenanceAlternative.model_fields[key].is_required()
            }
            try:
                rows.append(MaintenanceAlternative.model_validate(payload))
            except Exception as exc:
                raise ValueError(f"invalid maintenance option at row {line_number}: {exc}") from exc
    return rows


def run_decision_analysis(metadata_path: str | Path, options_path: str | Path, output_dir: str | Path):
    metadata = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    options = _read_option_rows(Path(options_path))
    scenario = MaintenanceDecisionScenario.model_validate({**metadata, "alternatives": options})
    report = evaluate_maintenance_decisions(scenario)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "maintenance_decision_report.json").write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    decisions = [
        {
            "asset_id": item.asset_id,
            "status": item.status,
            "baseline_option_id": item.baseline_option_id,
            "recommended_option_id": item.recommended_option_id,
            "recommended_action_kind": item.recommended_action_kind,
            "recommended_expected_cost_npv_toman": item.recommended_expected_cost_npv_toman,
            "expected_cost_savings_vs_continue_toman": item.expected_cost_savings_vs_continue_toman,
            "recommended_expected_availability_fraction": item.recommended_expected_availability_fraction,
        }
        for item in report.decisions
    ]
    with (out_dir / "asset_maintenance_decisions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(decisions[0]) if decisions else ["asset_id"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(decisions)
    evaluations = [item for decision in report.decisions for item in decision.option_evaluations]
    write_records_csv(out_dir / "maintenance_option_evaluations.csv", evaluations)
    for decision in report.decisions:
        print(f"{decision.asset_id}: {decision.recommended_action_kind or 'no feasible option'} ({decision.recommended_option_id or '-'})")
    print(f"Output: {out_dir}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", required=True)
    parser.add_argument("--options", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    run_decision_analysis(args.metadata, args.options, args.output_dir)


if __name__ == "__main__":
    main()
