"""Estimate repairable-asset reliability from registry and service-event CSVs."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from mepo.estimation.contracts import (
    AssetRegistryRecord, AssetServiceEventRecord, ObservationMetadataRecord,
    validate_unique_ids,
)
from mepo.estimation.ingestion import read_validated_csv, write_records_csv
from mepo.economics.reliability import estimate_asset_reliability


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_estimator(
    asset_registry_path: str | Path,
    service_events_path: str | Path,
    observation_metadata_path: str | Path,
    output_dir: str | Path,
    *, confidence_level: float = 0.95,
):
    registry_path = Path(asset_registry_path)
    events_path = Path(service_events_path)
    metadata_path = Path(observation_metadata_path)
    metadata = ObservationMetadataRecord.model_validate_json(metadata_path.read_text(encoding="utf-8"))
    registry = read_validated_csv(registry_path, AssetRegistryRecord)
    events = read_validated_csv(events_path, AssetServiceEventRecord)
    validate_unique_ids(registry, "asset_id")
    validate_unique_ids(events, "service_event_id")
    zone = ZoneInfo(metadata.timezone)
    observation_start = datetime.combine(metadata.observation_start, time.min, tzinfo=zone)
    observation_end = datetime.combine(metadata.observation_end_exclusive, time.min, tzinfo=zone)
    result = estimate_asset_reliability(
        registry,
        events,
        observation_start=observation_start,
        observation_end_exclusive=observation_end,
        observation_timezone=metadata.timezone,
        confidence_level=confidence_level,
        data_provenance=metadata.data_provenance,
        data_provenance_note=(
            f"{metadata.source_system}; {metadata.coverage_notes}; "
            f"observation window {metadata.observation_start} to {metadata.observation_end_exclusive}"
        ),
        source_hashes={
            "asset_registry": _sha256(registry_path),
            "asset_service_events": _sha256(events_path),
            "observation_metadata": _sha256(metadata_path),
        },
    )
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "asset_reliability_report.json").write_text(
        json.dumps(result.report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_records_csv(out_dir / "asset_reliability_by_asset.csv", result.asset_estimates)
    write_records_csv(out_dir / "asset_reliability_by_group.csv", result.group_estimates)
    print(f"Assets estimated: {result.report.asset_count_estimated}/{result.report.asset_count_registered}")
    print(f"Repair events: {result.report.repair_event_count}; completed repairs: {result.report.completed_repair_event_count}")
    print(f"Output: {out_dir}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-registry", required=True)
    parser.add_argument("--service-events", required=True)
    parser.add_argument("--observation-metadata", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--confidence-level", type=float, default=0.95)
    args = parser.parse_args()
    run_estimator(
        args.asset_registry, args.service_events, args.observation_metadata,
        args.output_dir, confidence_level=args.confidence_level,
    )


if __name__ == "__main__":
    main()
