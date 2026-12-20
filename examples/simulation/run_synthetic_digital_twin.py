"""Run the synthetic MEPO 0.11 policy comparison."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import platform

import numpy
import pydantic
import scipy

from mepo.simulation.engine import compare_policies
from examples.simulation.build_synthetic_scenario import build_synthetic_scenario


def _resize_assets(listing) -> None:
    """Keep the 0.11 physical-asset registry coherent when toy capacity changes."""
    # The demo intentionally leaves physical_asset_ids empty, so the engine
    # creates deterministic per-Listing identifiers from capacity_units.
    listing.physical_asset_ids = []


def main() -> None:
    base = build_synthetic_scenario("balanced_base")
    owned_heavy = base.model_copy(deep=True, update={"policy_id": "owned_heavy"})
    for listing in owned_heavy.listings:
        if listing.channel == "owned_listing":
            listing.capacity_units += 2
        else:
            listing.capacity_units = max(0, listing.capacity_units - 1)
        _resize_assets(listing)

    marketplace_heavy = base.model_copy(deep=True, update={"policy_id": "marketplace_heavy"})
    for listing in marketplace_heavy.listings:
        if listing.channel == "owned_listing":
            listing.capacity_units = max(0, listing.capacity_units - 1)
        else:
            listing.capacity_units += 1
        _resize_assets(listing)

    result = compare_policies(
        [base, owned_heavy, marketplace_heavy], replications=100, seed=20261220
    )
    out_dir = Path("outputs/0.11")
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "model_name": result.model_name,
        "model_version": result.model_version,
        "replications": result.replications,
        "base_seed": result.base_seed,
        "common_random_numbers": result.common_random_numbers,
        "mean_differences_vs_first_policy": result.mean_differences_vs_first_policy,
        "policies": [
            {
                "scenario_id": policy.scenario_id,
                "policy_id": policy.policy_id,
                "input_sha256": policy.input_sha256,
                "aggregate_metrics": {
                    name: summary.model_dump(mode="json")
                    for name, summary in policy.aggregate_metrics.items()
                },
                "per_asset_aggregates": policy.per_asset_aggregates,
                "hourly_arrival_aggregates": [x.model_dump(mode="json") for x in policy.hourly_arrival_aggregates],
                "weekday_arrival_aggregates": [x.model_dump(mode="json") for x in policy.weekday_arrival_aggregates],
                "weekday_occurrence_counts": policy.weekday_occurrence_counts,
                "limitations": policy.limitations,
            }
            for policy in result.policies
        ],
    }
    (out_dir / "policy_comparison_summary.json").write_text(
        json.dumps(summary_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    rows = []
    for policy in result.policies:
        row = {"policy_id": policy.policy_id}
        for metric, summary in policy.aggregate_metrics.items():
            row[f"{metric}_mean"] = summary.mean
            row[f"{metric}_p05"] = summary.p05
            row[f"{metric}_p95"] = summary.p95
        rows.append(row)
    with (out_dir / "policy_comparison.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    per_asset_rows = []
    temporal_rows = []
    for policy in result.policies:
        for item in policy.per_asset_aggregates:
            per_asset_rows.append({"policy_id": policy.policy_id, **item})
        for index, summary in enumerate(policy.hourly_arrival_aggregates):
            temporal_rows.append({
                "policy_id": policy.policy_id,
                "profile_type": "mean_arrivals_per_day_by_hour",
                "period_index": index,
                "occurrences_in_horizon": policy.horizon_days,
                **summary.model_dump(),
            })
        for index, summary in enumerate(policy.weekday_arrival_aggregates):
            temporal_rows.append({
                "policy_id": policy.policy_id,
                "profile_type": "mean_arrivals_per_weekday_occurrence",
                "period_index": index,
                "occurrences_in_horizon": policy.weekday_occurrence_counts[index],
                **summary.model_dump(),
            })
    with (out_dir / "per_asset_aggregates.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(per_asset_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(per_asset_rows)
    with (out_dir / "temporal_arrival_profiles.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(temporal_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(temporal_rows)

    lines = [
        "# MEPO 0.11 — Synthetic Event Simulation",
        "",
        "**Provenance:** fully synthetic software-validation fixture; not observed market evidence.",
        "**Replications:** 100 per policy; identical temporal profiles and request-level random streams.",
        "**Arrival process:** mean-normalized hourly and weekday piecewise-constant Poisson multipliers.",
        "**Capacity:** shared physical asset identities and owner-wide capacity ceiling are enforced.",
        "",
        "| Policy | Mean delivered | Fulfilment rate | Contribution (Toman) | Unique-asset utilization | Owner capacity utilization |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for policy in result.policies:
        m = policy.aggregate_metrics
        lines.append(
            f"| {policy.policy_id} | {m['deliveries_completed'].mean:.2f} "
            f"| {m['fulfilment_rate_selected_requests'].mean:.3f} "
            f"| {m['platform_contribution_toman'].mean:,.0f} "
            f"| {m['rental_asset_utilization'].mean:.3f} "
            f"| {m['owner_shared_capacity_utilization'].mean:.3f} |"
        )
    lines += [
        "", "## Per physical asset results", "",
        "| Policy | Asset | Channel | Owner | Listings | Deliveries | Mean utilization |",
        "|---|---|---|---|---|---:|---:|",
    ]
    for policy in result.policies:
        for asset in policy.per_asset_aggregates:
            lines.append(
                f"| {policy.policy_id} | {asset['asset_id']} | {asset['channel']} "
                f"| {asset['owner_id'] or '—'} | {', '.join(asset['listing_ids'])} "
                f"| {asset['deliveries_mean']:.2f} | {asset['utilization_mean']:.3f} |"
            )
    lines += [
        "", "## Accounting and interpretation boundary", "",
        "Per-rental contribution follows the management contribution formula, but excludes purchase capex, owned fixed-cost carry, taxes, financing, refunds, deposits, working capital and full settlement timing. It is not NPV or a complete profit statement.",
        "Per-Listing utilization denominators overlap when the same physical asset is exposed through multiple Listings. System-wide rental_asset_utilization instead uses unique physical assets only; do not sum per-Listing utilization.",
        "The hourly and weekday multipliers and the Listing-level KM duration curve in this demo are synthetic assumptions. Real profiles must be estimated from time-stamped request data with sufficient coverage and a documented timezone/calendar anchor.",
        "Do not infer that owned-heavy sourcing is economically superior from this demo: added owned capacity has no acquisition capex or fixed ownership carry in this simulator.",
        "Policy changes only alter represented capacities; customer selection probabilities remain fixed and the simulator never switches a request to another Listing.",
        "", "## Interpretation notes", "", *[f"- {item}" for item in result.policies[0].limitations]
    ]
    (out_dir / "policy_comparison_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    scenario_path = Path("data/synthetic/simulation/event_simulation_scenario_0_11.json")
    scenario_path.parent.mkdir(parents=True, exist_ok=True)
    scenario_path.write_text(base.model_dump_json(indent=2), encoding="utf-8")
    output_names = [
        "policy_comparison_summary.json", "policy_comparison.csv", "policy_comparison_report.md",
        "per_asset_aggregates.csv", "temporal_arrival_profiles.csv",
    ]
    output_hashes = {
        name: hashlib.sha256((out_dir / name).read_bytes()).hexdigest()
        for name in output_names
    }
    manifest = {
        "experiment": "mepo_0_11_synthetic_event_simulation_policy_comparison",
        "model_version": "0.11.0",
        "data_provenance": "synthetic",
        "data_provenance_note": "Software validation fixture only; not observed market evidence.",
        "replications_per_policy": 100,
        "base_seed": 20261220,
        "policy_ids": [x.policy_id for x in result.policies],
        "common_random_numbers": True,
        "scenario_input": {
            "path": scenario_path.as_posix(),
            "sha256": hashlib.sha256(scenario_path.read_bytes()).hexdigest(),
        },
        "software": {
            "python": platform.python_version(),
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "pydantic": pydantic.__version__,
        },
        "outputs_sha256": output_hashes,
    }
    (out_dir / "experiment_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("\n".join(lines[:12]))
    print(f"\nWrote outputs to {out_dir}")


if __name__ == "__main__":
    main()
