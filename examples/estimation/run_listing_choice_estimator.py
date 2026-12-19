"""Run the MEPO 0.5 listing-choice estimator on a validated exposure CSV."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mepo.estimation.choice import estimate_listing_choice
from mepo.estimation.contracts import ListingExposureRecord, validate_choice_sets
from mepo.estimation.ingestion import read_validated_csv, write_records_csv


def run_estimator(
    input_path: str | Path,
    output_dir: str | Path,
    provenance: str,
    provenance_note: str,
):
    records = read_validated_csv(input_path, ListingExposureRecord)
    validate_choice_sets(records)
    output = estimate_listing_choice(
        records,
        data_provenance=provenance,
        data_provenance_note=provenance_note,
    )
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "choice_model_report.json").write_text(
        json.dumps(output.report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_records_csv(out_dir / "choice_probabilities.csv", output.probabilities)

    print(f"Choice sets used: {output.report.choice_sets_used}")
    print(f"Selected / no-purchase: {output.report.selected_listing_count} / {output.report.no_purchase_count}")
    print(f"McFadden pseudo-R2: {output.report.mcfadden_pseudo_r_squared:.4f}")
    for coefficient in output.report.coefficients:
        print(
            f"{coefficient.feature}: beta={coefficient.coefficient:.4f}, "
            f"OR={coefficient.odds_ratio:.4f}, p={coefficient.p_value:.4g}"
        )
    print(f"Outputs: {out_dir}")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="CSV containing listing_exposures rows")
    parser.add_argument("--output-dir", required=True, help="Directory for report and probabilities")
    parser.add_argument(
        "--provenance", required=True, choices=["synthetic", "observed", "mixed"],
        help="Declared provenance of the supplied exposure records",
    )
    parser.add_argument("--provenance-note", required=True, help="Source and extraction note")
    args = parser.parse_args()
    run_estimator(args.input, args.output_dir, args.provenance, args.provenance_note)


if __name__ == "__main__":
    main()
