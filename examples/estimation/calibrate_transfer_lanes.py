"""Summarize observed geographic transfer lanes from asset-transfer event CSV."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from mepo.estimation.transfers import TransferLaneEstimate, calibrate_transfer_lanes_from_csv


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--provenance", choices=["synthetic", "observed", "mixed"], required=True)
    parser.add_argument("--provenance-note", required=True)
    args = parser.parse_args()

    report = calibrate_transfer_lanes_from_csv(
        args.input,
        provenance=args.provenance,
        provenance_note=args.provenance_note,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "transfer_lane_calibration_report.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    rows = [item.model_dump(mode="json") for item in report.estimates]
    columns = list(TransferLaneEstimate.model_fields)
    with (args.output_dir / "transfer_lane_calibration.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "" if row.get(key) is None else row.get(key) for key in columns})
    print(f"Records={report.source_record_count}; OD-category groups={len(report.estimates)}")
    print(f"Input SHA-256={report.input_sha256}")
    print(f"Warnings={len(report.warnings)}")
    print(f"Wrote outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
