"""Validated dataset loading and baseline estimation orchestration.

This is an analytical batch pipeline, not a production data integration service.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Type

from pydantic import BaseModel

from mepo.estimation.contracts import (
    AssetRegistryRecord,
    CostEventRecord,
    DemandRequestRecord,
    FinancialTransactionRecord,
    ObservationMetadataRecord,
    RentalDurationRecord,
    SegmentMonthCoverageRecord,
    SupplierContractRecord,
    validate_unique_ids,
)
from mepo.estimation.demand import estimate_monthly_demand, coverage_map_from_records
from mepo.estimation.duration import grouped_kaplan_meier
from mepo.estimation.ingestion import read_validated_csv
from mepo.estimation.results import EstimationRunReport
from mepo.schemas.contracts import build_run_metadata, stable_payload_hash


P0_MODELS: dict[str, Type[BaseModel]] = {
    "demand_requests.csv": DemandRequestRecord,
    "rental_episodes.csv": RentalDurationRecord,
    "asset_registry.csv": AssetRegistryRecord,
    "financial_transactions.csv": FinancialTransactionRecord,
    "cost_events.csv": CostEventRecord,
    "supplier_contracts.csv": SupplierContractRecord,
    "segment_month_coverage.csv": SegmentMonthCoverageRecord,
}
UNIQUE_FIELDS = {
    "demand_requests.csv": "request_id",
    "rental_episodes.csv": "rental_id",
    "asset_registry.csv": "asset_id",
    "financial_transactions.csv": "transaction_id",
    "cost_events.csv": "cost_event_id",
    "supplier_contracts.csv": "contract_id",
}


def load_p0_dataset(data_dir: str | Path, metadata_path: str | Path):
    """Load and validate the mandatory P0 records and dataset metadata."""
    data_dir = Path(data_dir)
    metadata_path = Path(metadata_path)
    metadata = ObservationMetadataRecord.model_validate_json(metadata_path.read_text(encoding="utf-8"))
    records: dict[str, list[BaseModel]] = {}
    for filename, model in P0_MODELS.items():
        path = data_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"required P0 file is missing: {path}")
        rows = read_validated_csv(path, model)
        field = UNIQUE_FIELDS.get(filename)
        if field:
            validate_unique_ids(rows, field)
        records[filename] = rows

    coverage_rows = records["segment_month_coverage.csv"]
    coverage_keys = [(r.equipment_category, r.location_id, r.period_start) for r in coverage_rows]
    if len(coverage_keys) != len(set(coverage_keys)):
        raise ValueError("duplicate segment-month coverage records")

    start = metadata.observation_start
    end = metadata.observation_end_exclusive
    requests = records["demand_requests.csv"]
    for row in requests:
        request_day = row.request_received_at.date()
        if not start <= request_day < end:
            raise ValueError(
                f"request {row.request_id} falls outside metadata observation window "
                f"[{start}, {end})"
            )
    for row in records["rental_episodes.csv"]:
        delivered_day = row.delivered_at.date()
        if not start <= delivered_day < end:
            raise ValueError(
                f"rental {row.rental_id} delivery date falls outside metadata observation window "
                f"[{start}, {end}); this baseline uses delivery cohorts observed in the declared window"
            )
        observed_end = row.actual_return_at or row.competing_event_at or row.observed_through_at
        if observed_end and observed_end > metadata.extraction_timestamp:
            raise ValueError(
                f"rental {row.rental_id} observation end exceeds dataset extraction_timestamp"
            )
    for row in records["financial_transactions.csv"]:
        if row.occurred_at > metadata.extraction_timestamp:
            raise ValueError(f"financial transaction {row.transaction_id} occurs after extraction_timestamp")
    for row in records["cost_events.csv"]:
        if row.occurred_at > metadata.extraction_timestamp:
            raise ValueError(f"cost event {row.cost_event_id} occurs after extraction_timestamp")

    # Coverage is measured only over the intersection between the declared
    # observation window and each calendar month. The contract stores the full
    # calendar month length as calendar_days, while this check applies the
    # partial-window exposure limit.
    coverage_by_key = {
        (r.equipment_category, r.location_id, r.period_start): r
        for r in coverage_rows
    }
    # Require an explicit coverage row for every month of every declared
    # segment, including months with zero requests. A missing export month must
    # not be silently interpreted as zero demand or zero observed exposure.
    segments = sorted(
        {(row.equipment_category, row.location_id) for row in coverage_rows}
        | {(row.equipment_category, row.location_id) for row in requests}
    )
    month_starts: list[date] = []
    cursor = date(start.year, start.month, 1)
    while cursor < end:
        month_starts.append(cursor)
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    for category, location in segments:
        for month_start in month_starts:
            key = (category, location, month_start)
            if key not in coverage_by_key:
                raise ValueError(
                    f"missing segment-month coverage for {category}/{location}/{month_start}; "
                    "record zero observed days with a missing-period note when the source was not captured"
                )

    transaction_ids = {row.transaction_id for row in records["financial_transactions.csv"]}
    for cost in records["cost_events.csv"]:
        if cost.financial_transaction_id and cost.financial_transaction_id not in transaction_ids:
            raise ValueError(
                f"cost event {cost.cost_event_id} references missing financial transaction "
                f"{cost.financial_transaction_id}"
            )

    # Supplier contract versions for the same owner/category may touch at an
    # effective boundary but must not overlap.
    contract_groups: dict[tuple[str, str], list[SupplierContractRecord]] = {}
    for contract in records["supplier_contracts.csv"]:
        contract_groups.setdefault((contract.owner_id, contract.equipment_category), []).append(contract)
    for key, contracts in contract_groups.items():
        ordered = sorted(contracts, key=lambda row: row.effective_from)
        for left, right in zip(ordered, ordered[1:]):
            if left.effective_to_exclusive is None or left.effective_to_exclusive > right.effective_from:
                raise ValueError(f"overlapping supplier contract effective periods for {key}")

    for (category, location, month_start), row in coverage_by_key.items():
        if month_start.month == 12:
            month_end = date(month_start.year + 1, 1, 1)
        else:
            month_end = date(month_start.year, month_start.month + 1, 1)
        if month_start >= end or month_end <= start:
            continue
        overlap_start = max(start, month_start)
        overlap_end = min(end, month_end)
        analysis_window_days = (overlap_end - overlap_start).days
        if row.observed_days > analysis_window_days:
            raise ValueError(
                f"coverage observed_days={row.observed_days} exceeds {analysis_window_days} days "
                f"inside the declared observation window for {category}/{location}/{month_start}"
            )

    return metadata, records


def run_baseline_estimators(
    data_dir: str | Path,
    metadata_path: str | Path,
    *,
    confidence_level: float = 0.95,
    duration_horizon_days: float | None = None,
) -> tuple[EstimationRunReport, list[str]]:
    """Run descriptive demand and rental-duration estimation on a P0 batch."""
    metadata, records = load_p0_dataset(data_dir, metadata_path)
    requests = records["demand_requests.csv"]
    rentals = records["rental_episodes.csv"]
    competing_rentals = [row for row in rentals if row.is_competing_event]
    return_duration_rows = [row for row in rentals if not row.is_competing_event]
    coverage_rows = records["segment_month_coverage.csv"]
    coverage_map = coverage_map_from_records(coverage_rows)

    segments = sorted({(r.equipment_category, r.location_id) for r in coverage_rows})
    if not segments:
        segments = sorted({(r.equipment_category, r.location_id) for r in requests})
    demand = estimate_monthly_demand(
        requests,
        observation_start=metadata.observation_start,
        observation_end_exclusive=metadata.observation_end_exclusive,
        segments=segments,
        confidence_level=confidence_level,
        exposure_days_by_segment_month=coverage_map,
    )
    effective_duration_horizon = duration_horizon_days
    if return_duration_rows and effective_duration_horizon is None:
        # Use a common horizon supported by every group so RMST values remain
        # comparable across categories/locations/channels without extrapolating.
        group_maxima: dict[tuple[str, str, str], float] = {}
        for row in return_duration_rows:
            key = (row.equipment_category, row.location_id, row.channel)
            group_maxima[key] = max(group_maxima.get(key, 0.0), float(row.duration_days))
        effective_duration_horizon = min(group_maxima.values())
    duration = grouped_kaplan_meier(
        return_duration_rows,
        restriction_horizon_days=effective_duration_horizon,
    ) if return_duration_rows else []

    warnings: list[str] = []
    partial_groups = [row for row in demand if row.coverage_status != "complete"]
    if partial_groups:
        warnings.append(
            f"{len(partial_groups)} segment-month demand estimate(s) have partial or zero source exposure; "
            "interpret rates with their coverage metadata and do not treat unobserved periods as zero demand."
        )
    if not records["financial_transactions.csv"]:
        warnings.append("financial_transactions.csv contains no rows; no financial reconciliation can be attempted.")
    if not records["cost_events.csv"]:
        warnings.append("cost_events.csv contains no rows; operating-cost calibration is unavailable.")
    if competing_rentals:
        warnings.append(
            f"{len(competing_rentals)} rental episode(s) ended in a competing event (lost/written-off/other) "
            "and were excluded from Kaplan-Meier return-duration estimates; use a future competing-risks model."
        )
    request_by_id = {row.request_id: row for row in requests}
    orphan_rentals = [row.rental_id for row in rentals if row.request_id not in request_by_id]
    if orphan_rentals:
        warnings.append(
            f"{len(orphan_rentals)} rental episode(s) do not link to a request in the supplied demand extract. "
            "Check history window and ID linkage; do not silently discard them."
        )
    for rental in rentals:
        request = request_by_id.get(rental.request_id)
        if request is not None:
            if request.outcome != "converted_to_rental":
                raise ValueError(f"rental {rental.rental_id} links to non-converted request {rental.request_id}")
            if request.selected_listing_id != rental.listing_id or request.selected_channel != rental.channel:
                raise ValueError(
                    f"rental {rental.rental_id} listing/channel conflicts with the customer-selected listing "
                    f"on request {rental.request_id}"
                )

    assets = {row.asset_id: row for row in records["asset_registry.csv"]}
    missing_assets = [row.rental_id for row in rentals if row.asset_id not in assets]
    if missing_assets:
        warnings.append(
            f"{len(missing_assets)} rental episode(s) refer to asset IDs absent from asset_registry.csv."
        )
    for row in rentals:
        asset = assets.get(row.asset_id)
        if asset and (asset.channel != row.channel or asset.equipment_category != row.equipment_category):
            raise ValueError(
                f"rental {row.rental_id} conflicts with asset registry channel/category for {row.asset_id}"
            )
        if asset and row.channel == "third_party_listing":
            active_contract = any(
                contract.owner_id == asset.owner_id
                and contract.equipment_category == row.equipment_category
                and contract.effective_from <= row.delivered_at.date()
                and (contract.effective_to_exclusive is None or row.delivered_at.date() < contract.effective_to_exclusive)
                for contract in records["supplier_contracts.csv"]
            )
            if not active_contract:
                warnings.append(
                    f"rental {row.rental_id} has no supplier contract covering its delivery date; "
                    "verify historical contract coverage."
                )

    # Record source-table counts even when a table is not directly consumed by
    # the current estimators; these P0 tables are part of the future economic
    # calibration package and must not disappear from provenance.
    input_payload = {
        "observation_metadata": metadata.model_dump(mode="json"),
        "source_tables": {
            filename: [row.model_dump(mode="json") for row in rows]
            for filename, rows in records.items()
        },
    }
    config_payload = {
        "demand_estimator": "monthly_constant_rate_poisson_mle_with_exact_garwood_interval",
        "confidence_level": confidence_level,
        "duration_estimator": "kaplan_meier_with_right_censoring",
        "requested_duration_horizon_days": duration_horizon_days,
        "effective_common_duration_horizon_days": effective_duration_horizon,
        "observation_start": metadata.observation_start.isoformat(),
        "observation_end_exclusive": metadata.observation_end_exclusive.isoformat(),
    }
    run_meta = build_run_metadata(
        model_name="mepo.estimation.baseline_batch",
        model_version="0.4.0",
        input_contract_version="0.4.0",
        optimality_scope="descriptive estimation only; no optimization solver is used",
        assumptions=[
            "Each demand_requests row is one distinct customer rental-intent event.",
            "Request arrivals follow a constant-rate Poisson process within each reported month/segment for interval estimation.",
            "The segment-month exposure table correctly identifies observed demand-capture days.",
            "Kaplan-Meier censoring is non-informative within each equipment/category/location/channel group.",
            "Rental duration begins at physical delivery and ends at physical return or the observed-through administrative censoring time.",
            "Lost, written-off and other terminal competing events are retained in source data but excluded from the simple Kaplan-Meier estimator.",
        ],
        limitations=[
            "Monthly rates are descriptive baselines, not seasonal or causal forecasts.",
            "No causal stockout correction is applied; recorded lost requests are counted as observed demand.",
            "No customer-choice or price-elasticity model is fitted.",
            "Financial transactions and cost events are validated and hashed but not yet reconciled into a profit estimate by this runner.",
            "Supplier response, informative censoring, competing risks and asset loss require later models.",
        ],
        input_payload=input_payload,
        config_payload=config_payload,
    )
    source_counts = {filename: len(rows) for filename, rows in records.items()}
    report = EstimationRunReport(
        report_id=f"MEPO-EST-{stable_payload_hash({'inputs': input_payload, 'config': config_payload})[:12]}",
        model_name="MEPO 0.4.0 observed-data baseline estimation",
        data_provenance=metadata.data_provenance,
        data_provenance_note=(
            f"dataset_id={metadata.dataset_id}; source_system={metadata.source_system}; "
            f"extracted_at={metadata.extraction_timestamp.isoformat()}; timezone={metadata.timezone}; "
            + ("synthetic records are for software validation only." if metadata.data_provenance == "synthetic"
               else "estimates remain conditional on declared coverage and capture quality.")
        ),
        observation_start=metadata.observation_start,
        observation_end_exclusive=metadata.observation_end_exclusive,
        demand_request_records=len(requests),
        rental_episode_records=len(rentals),
        rental_duration_records_excluded_competing_risks=len(competing_rentals),
        source_record_counts=source_counts,
        validation_warnings=warnings,
        demand_estimates=demand,
        rental_duration_estimates=duration,
        run_metadata=run_meta,
    )
    return report, warnings
