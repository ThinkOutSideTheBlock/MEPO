"""Run MEPO 0.26 outsourced-service calibration from validated CSV inputs."""
from __future__ import annotations

import argparse
from datetime import datetime, time
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from mepo.estimation.contracts import CostEventRecord, ObservationMetadataRecord
from mepo.estimation.ingestion import read_validated_csv
from mepo.estimation.outsourced_service import estimate_outsourced_service_calibration
from mepo.estimation.outsourced_service_contracts import (
    OutsourcedServiceCaseRecord,
    OutsourcedServiceCostLinkRecord,
    OutsourcedServiceObservationDataset,
)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "data/synthetic/outsourced_service"
DEFAULT_OUTPUT = ROOT / "outputs/0.26"


def run_estimator(input_dir: Path, output_dir: Path, minimum_group_count: int = 30):
    metadata = ObservationMetadataRecord.model_validate_json(
        (input_dir / "observation_metadata.json").read_text(encoding="utf-8")
    )
    cases = read_validated_csv(input_dir / "outsourced_service_cases.csv", OutsourcedServiceCaseRecord)
    costs = read_validated_csv(input_dir / "outsourced_service_cost_events.csv", CostEventRecord)
    links = read_validated_csv(input_dir / "outsourced_service_cost_links.csv", OutsourcedServiceCostLinkRecord)
    zone = ZoneInfo(metadata.timezone)
    cutoff = datetime.combine(metadata.observation_end_exclusive, time.min, tzinfo=zone)
    dataset = OutsourcedServiceObservationDataset(
        metadata=metadata,
        observation_end_exclusive_at=cutoff,
        service_cases=cases,
        cost_events=costs,
        cost_links=links,
    )
    report = estimate_outsourced_service_calibration(
        dataset,
        minimum_group_count=minimum_group_count,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "outsourced_service_calibration_report.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    stage_rows = [row.model_dump(mode="json") for row in report.stage_estimates]
    sla_rows = [row.model_dump(mode="json") for row in report.sla_summaries]
    (output_dir / "stage_estimates.json").write_text(
        json.dumps(stage_rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "sla_summaries.json").write_text(
        json.dumps(sla_rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# MEPO 0.26 Outsourced-Service Calibration",
        "",
        f"- Dataset: `{report.dataset_id}`",
        f"- Provenance: **{report.data_provenance.upper()}**",
        f"- Cases: {report.case_count}",
        f"- Accepted response cases: {report.accepted_response_cases}",
        f"- Rejected response cases: {report.rejected_response_cases}",
        f"- No response by cutoff: {report.no_response_cases}",
        f"- Released cases: {report.released_cases}",
        f"- Terminal cases: {report.terminal_cases}",
        "",
        "## Stage estimates",
        "",
        "| Stage | Group | Entered | Completed | Competing | Right-censored | CIF P50 hours | CIF P90 hours |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report.stage_estimates:
        lines.append(
            f"| {row.stage} | {row.group_dimension}={row.group_value or 'all'} | "
            f"{row.observations_entered} | {row.completed_events} | {row.competing_events} | "
            f"{row.right_censored} | {row.completion_cif_p50_hours if row.completion_cif_p50_hours is not None else 'not reached'} | "
            f"{row.completion_cif_p90_hours if row.completion_cif_p90_hours is not None else 'not reached'} |"
        )
    lines += ["", "## Cost data quality", ""]
    for key, value in report.cost_data_quality.model_dump().items():
        lines.append(f"- {key}: {value}")
    lines += ["", "## Interpretation warnings", ""]
    lines.extend(f"- {warning}" for warning in report.warnings)
    lines += [
        "",
        "Synthetic data validates software mechanics only. Use real, privacy-safe, source-reconciled records before drawing provider or marketplace conclusions.",
    ]
    (output_dir / "outsourced_service_calibration_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--minimum-group-count", type=int, default=30)
    args = parser.parse_args()
    report = run_estimator(args.input_dir, args.output_dir, args.minimum_group_count)
    print(f"cases={report.case_count} stage_groups={len(report.stage_estimates)} sla_groups={len(report.sla_summaries)}")
    print(f"output={args.output_dir}")


if __name__ == "__main__":
    main()
