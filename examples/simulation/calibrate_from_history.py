"""Build an empirical simulation calibration bundle from de-identified history."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from mepo.estimation.contracts import DemandRequestRecord, RentalDurationRecord
from mepo.estimation.ingestion import read_validated_csv
from mepo.estimation.temporal import TemporalExposureRecord
from mepo.simulation.calibration import (
    CalibrationSourceArtifact, apply_calibration_bundle, build_calibration_bundle,
)
from mepo.simulation.contracts import EventSimulationConfig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", required=True, type=Path)
    parser.add_argument("--temporal-coverage", required=True, type=Path)
    parser.add_argument("--rentals", required=True, type=Path)
    parser.add_argument("--provenance-note", required=True)
    parser.add_argument("--data-provenance", required=True, choices=["synthetic", "observed", "mixed"])
    parser.add_argument("--prior-exposure-hours", type=float, default=24.0)
    parser.add_argument("--output-bundle", required=True, type=Path)
    parser.add_argument("--config-input", type=Path)
    parser.add_argument("--config-output", type=Path)
    parser.add_argument("--require-duration-profiles", action="store_true")
    parser.add_argument(
        "--allow-nonconverged-temporal", action="store_true",
        help="Explicitly allow a provisional temporal fit that did not converge.",
    )
    args = parser.parse_args()

    if (args.config_input is None) != (args.config_output is None):
        parser.error("--config-input and --config-output must be supplied together")

    requests = read_validated_csv(args.requests, DemandRequestRecord)
    coverage = read_validated_csv(args.temporal_coverage, TemporalExposureRecord)
    rentals = read_validated_csv(args.rentals, RentalDurationRecord)
    bundle = build_calibration_bundle(
        requests,
        coverage,
        rentals,
        prior_exposure_hours=args.prior_exposure_hours,
        provenance_note=args.provenance_note,
        data_provenance=args.data_provenance,
        source_artifacts=[
            CalibrationSourceArtifact(
                source_role=role,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                row_count=len(rows),
            )
            for role, path, rows in [
                ("demand_requests", args.requests, requests),
                ("temporal_hourly_coverage", args.temporal_coverage, coverage),
                ("rental_episodes", args.rentals, rentals),
            ]
        ],
    )
    args.output_bundle.parent.mkdir(parents=True, exist_ok=True)
    args.output_bundle.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")

    if args.config_input is not None:
        raw = json.loads(args.config_input.read_text(encoding="utf-8"))
        config = EventSimulationConfig.model_validate(raw)
        calibrated = apply_calibration_bundle(
            config, bundle,
            require_duration_profiles=args.require_duration_profiles,
            allow_nonconverged_temporal_profiles=args.allow_nonconverged_temporal,
        )
        args.config_output.parent.mkdir(parents=True, exist_ok=True)
        args.config_output.write_text(calibrated.model_dump_json(indent=2), encoding="utf-8")
        print(f"Wrote calibrated simulation config: {args.config_output}")

    print(f"Requests={len(requests)}; hourly coverage rows={len(coverage)}; rentals={len(rentals)}")
    print(f"Temporal profiles={len(bundle.temporal_profiles)}; KM duration profiles={len(bundle.duration_profiles)}")
    print(f"Excluded competing duration events={bundle.excluded_competing_duration_events}")
    print(f"Wrote calibration bundle: {args.output_bundle}")
    for warning in bundle.warnings:
        print(f"WARNING: {warning}")


if __name__ == "__main__":
    main()
