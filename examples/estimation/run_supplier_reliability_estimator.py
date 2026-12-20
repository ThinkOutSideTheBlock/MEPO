"""Run MEPO supplier response and fulfillment reliability estimates."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.estimation.contracts import SupplierOfferEventRecord, validate_unique_ids
from mepo.estimation.ingestion import read_validated_csv, write_records_csv
from mepo.estimation.supplier import estimate_supplier_reliability


def run_estimator(
    input_path: str | Path,
    output_dir: str | Path,
    provenance: str,
    provenance_note: str,
):
    records = read_validated_csv(input_path, SupplierOfferEventRecord)
    validate_unique_ids(records, "offer_id")
    output = estimate_supplier_reliability(
        records,
        data_provenance=provenance,
        data_provenance_note=provenance_note,
    )
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "supplier_reliability_report.json").write_text(
        json.dumps(output.report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_records_csv(out_dir / "supplier_reliability_summaries.csv", output.summaries)

    summary = output.report.overall
    print(f"Offers received / eligible: {summary.offer_count_received} / {summary.response_eligible_offer_count}")
    print(f"Response rate: {summary.response_rate if summary.response_rate is not None else 'not estimable'}")
    print(f"Acceptance given response: {summary.acceptance_given_response_rate if summary.acceptance_given_response_rate is not None else 'not estimable'}")
    print(f"Unit fulfillment rate: {summary.unit_fulfillment_rate if summary.unit_fulfillment_rate is not None else 'not estimable'}")
    print(f"Outputs: {out_dir}")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="CSV containing supplier_offer_events rows")
    parser.add_argument("--output-dir", required=True, help="Directory for report and summaries")
    parser.add_argument(
        "--provenance", required=True, choices=["synthetic", "observed", "mixed"],
        help="Declared provenance of the supplied supplier offer events",
    )
    parser.add_argument("--provenance-note", required=True, help="Source and extraction/follow-up rule note")
    args = parser.parse_args()
    run_estimator(args.input, args.output_dir, args.provenance, args.provenance_note)


if __name__ == "__main__":
    main()
