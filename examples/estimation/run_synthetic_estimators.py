"""Run MEPO 0.4 descriptive demand and rental-duration estimators."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path

from mepo.estimation.contracts import DemandRequestRecord, RentalDurationRecord, SegmentMonthCoverageRecord
from mepo.estimation.demand import estimate_monthly_demand, coverage_map_from_records
from mepo.estimation.duration import grouped_kaplan_meier
from mepo.estimation.results import EstimationRunReport
from mepo.estimation.ingestion import read_validated_csv
from mepo.schemas.contracts import build_run_metadata

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "synthetic" / "estimation"
OUT = ROOT / "outputs" / "0.4"


def main() -> None:
    requests = read_validated_csv(DATA / "demand_requests.csv", DemandRequestRecord)
    rentals = read_validated_csv(DATA / "rental_episodes.csv", RentalDurationRecord)
    coverage_rows = read_validated_csv(DATA / "segment_month_coverage.csv", SegmentMonthCoverageRecord)
    coverage_map = coverage_map_from_records(coverage_rows)
    demand = estimate_monthly_demand(
        requests,
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 7, 1),
        segments=[
            ("bilirubin_device", "central"),
            ("bilirubin_device", "west"),
            ("hospital_bed", "central"),
            ("hospital_bed", "west"),
        ],
        exposure_days_by_segment_month=coverage_map,
    )
    duration = grouped_kaplan_meier(rentals, restriction_horizon_days=10.0)
    metadata = build_run_metadata(
        model_name="mepo.estimation.synthetic_baseline",
        model_version="0.4.0",
        input_contract_version="0.4.0",
        optimality_scope="descriptive estimators; no optimization solver is used",
        assumptions=[
            "Each demand_requests row is one distinct customer rental-intent event.",
            "Observation window is complete for the declared categories and locations.",
            "Kaplan-Meier censoring is non-informative within each category/location/channel group.",
            "Synthetic data are used only to validate software mechanics.",
        ],
        limitations=[
            "No seasonality-adjusted forecast is fitted.",
            "No customer-choice or price-elasticity model is fitted.",
            "No causal stockout correction is attempted; lost-no-availability is counted only when explicitly recorded.",
            "No market recommendation can be inferred from synthetic data.",
        ],
        input_payload={
            "demand_requests": [r.model_dump(mode="json") for r in requests],
            "rental_episodes": [r.model_dump(mode="json") for r in rentals],
            "segment_month_coverage": [r.model_dump(mode="json") for r in coverage_rows],
        },
        config_payload={"observation_start": "2026-01-01", "observation_end_exclusive": "2026-07-01", "duration_tau_days": 10.0},
        random_seed=20261219,
    )
    report = EstimationRunReport(
        report_id="synthetic-estimation-demo-2026-12-19",
        model_name="MEPO 0.4.0 demand and rental-duration estimation baseline",
        data_provenance="synthetic",
        data_provenance_note="Generated test observations; not empirical market evidence.",
        observation_start=date(2026, 1, 1),
        observation_end_exclusive=date(2026, 7, 1),
        demand_request_records=len(requests),
        rental_episode_records=len(rentals),
        source_record_counts={
            "demand_requests.csv": len(requests),
            "rental_episodes.csv": len(rentals),
            "segment_month_coverage.csv": len(coverage_rows),
        },
        demand_estimates=demand,
        rental_duration_estimates=duration,
        run_metadata=metadata,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "estimation_demo.json").write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    from mepo.estimation.ingestion import write_records_csv
    write_records_csv(OUT / "monthly_demand_estimates.csv", demand)
    write_records_csv(OUT / "rental_duration_estimates.csv", duration)
    lines = [
        "# MEPO 0.4.0 Synthetic Estimation Demo",
        "",
        f"- Demand requests: {len(requests)}",
        f"- Rental episodes: {len(rentals)}",
        f"- Segment-month coverage rows: {len(coverage_rows)}",
        "- Provenance: SYNTHETIC ONLY",
        "",
        "## Monthly demand rates (requests per 30 days)",
        "",
        "| Category | Location | Month | Requests | Converted | No-availability lost | Rate / 30d | 95% CI |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in demand:
        ci = f"[{row.poisson_ci_low_per_30_days:.2f}, {row.poisson_ci_high_per_30_days:.2f}]"
        lines.append(
            f"| {row.equipment_category} | {row.location_id} | {row.period_start:%Y-%m} | "
            f"{row.request_count} | {row.converted_count} | {row.unavailable_loss_count} | "
            f"{row.requests_per_30_days:.2f} | {ci} |"
        )
    lines += ["", "## Rental-duration estimates", "", "| Category | Location | Channel | n | Returned | Censored | Median days | RMST ≤10 days |", "|---|---|---|---:|---:|---:|---:|---:|"]
    for row in duration:
        median = "not reached" if row.median_duration_days is None else f"{row.median_duration_days:.2f}"
        lines.append(
            f"| {row.equipment_category} | {row.location_id} | {row.channel} | {row.observations} | "
            f"{row.completed_returns} | {row.right_censored_rentals} | {median} | "
            f"{row.restricted_mean_duration_days:.2f} |"
        )
    lines += ["", "## Interpretation limits", "", "These are descriptive estimates from generated data. They validate aggregation and survival-estimation code only. They are not real demand forecasts, rental-duration assumptions, or business recommendations."]
    (OUT / "estimation_demo.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Wrote outputs/0.4/estimation_demo.json and estimation_demo.md")
    print(f"requests={len(requests)} rental_episodes={len(rentals)} demand_groups={len(demand)} duration_groups={len(duration)}")


if __name__ == "__main__":
    main()
