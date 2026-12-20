"""Run the synthetic MEPO 0.9 policy comparison."""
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


def main() -> None:
    base = build_synthetic_scenario("balanced_base")
    owned_heavy = base.model_copy(deep=True, update={"policy_id": "owned_heavy"})
    for listing in owned_heavy.listings:
        if listing.channel == "owned_listing":
            listing.capacity_units += 2
        else:
            listing.capacity_units = max(0, listing.capacity_units - 1)
    marketplace_heavy = base.model_copy(deep=True, update={"policy_id": "marketplace_heavy"})
    for listing in marketplace_heavy.listings:
        if listing.channel == "owned_listing":
            listing.capacity_units = max(0, listing.capacity_units - 1)
        else:
            listing.capacity_units += 1
    result = compare_policies(
        [base, owned_heavy, marketplace_heavy], replications=100, seed=20261220
    )
    out_dir = Path("outputs/0.9")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "policy_comparison.json").write_text(
        result.model_dump_json(indent=2), encoding="utf-8"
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
    lines = [
        "# MEPO 0.9 — Synthetic Event Simulation",
        "",
        "**Provenance:** fully synthetic software-validation fixture; not observed market evidence.",
        "**Replications:** 100 per policy; same base seed and request-level random marks for common-random-number comparison.",
        "",
        "| Policy | Mean delivered | Mean fulfilment rate (selected) | Mean contribution (Toman) | Mean asset utilization |",
        "|---|---:|---:|---:|---:|",
    ]
    for policy in result.policies:
        m = policy.aggregate_metrics
        lines.append(
            f"| {policy.policy_id} | {m['deliveries_completed'].mean:.2f} "
            f"| {m['fulfilment_rate_selected_requests'].mean:.3f} "
            f"| {m['platform_contribution_toman'].mean:,.0f} "
            f"| {m['rental_asset_utilization'].mean:.3f} |"
        )
    lines += [
        "", "## Per-listing results", "",
        "| Policy | Listing | Channel | Owner | Capacity | Mean deliveries | Mean utilization | Mean contribution (Toman) |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ]
    for policy in result.policies:
        for listing in policy.per_listing_aggregates:
            lines.append(
                f"| {policy.policy_id} | {listing['listing_id']} | {listing['channel']} "
                f"| {listing['owner_id'] or '—'} | {listing['capacity_units']} "
                f"| {listing['deliveries_mean']:.2f} | {listing['utilization_mean']:.3f} "
                f"| {listing['platform_contribution_toman_mean']:,.0f} |"
            )
    lines += [
        "", "## Accounting and interpretation boundary", "",
        "Per-rental contribution follows the management contribution formula, but excludes purchase capex, owned fixed-cost carry, taxes, financing, refunds, deposits, working capital and full settlement timing. It is not NPV or a complete profit statement.",
        "Do not infer that owned-heavy sourcing is economically superior from this demo: added owned capacity has no acquisition capex or fixed ownership carry in this simulator.",
        "Policy changes only alter the capacities represented here; customer selection probabilities remain fixed and the simulator never switches a request to another Listing.",
        "", "## Interpretation notes", "", *[f"- {item}" for item in result.policies[0].limitations]
    ]
    (out_dir / "policy_comparison_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    scenario_path = Path("data/synthetic/simulation/event_simulation_scenario.json")
    scenario_path.parent.mkdir(parents=True, exist_ok=True)
    scenario_path.write_text(base.model_dump_json(indent=2), encoding="utf-8")
    output_names = ["policy_comparison.json", "policy_comparison.csv", "policy_comparison_report.md"]
    output_hashes = {
        name: hashlib.sha256((out_dir / name).read_bytes()).hexdigest()
        for name in output_names
    }
    manifest = {
        "experiment": "mepo_0_9_synthetic_event_simulation_policy_comparison",
        "model_version": "0.9.0",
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
    print("\n".join(lines[:10]))
    print(f"\nWrote outputs to {out_dir}")


if __name__ == "__main__":
    main()
