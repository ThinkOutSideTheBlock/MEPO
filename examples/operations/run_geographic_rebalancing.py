"""Solve a multi-zone, multi-period MEPO geographic asset-rebalancing scenario."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from mepo.operations.rebalancing import GeographicRebalancingScenario, solve_geographic_rebalancing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--time-limit", type=float, default=30.0)
    parser.add_argument("--mip-rel-gap", type=float, default=0.0)
    args = parser.parse_args()

    scenario = GeographicRebalancingScenario.model_validate(
        json.loads(args.input.read_text(encoding="utf-8"))
    )
    result = solve_geographic_rebalancing(
        scenario, time_limit_seconds=args.time_limit, mip_rel_gap=args.mip_rel_gap
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "geographic_rebalancing_plan.json").write_text(
        result.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    export_sets = [
        ("transfer_decisions.csv", [x.model_dump(mode="json") for x in result.transfer_decisions], [
            "lane_id", "origin_zone_id", "destination_zone_id", "departure_period", "arrival_period",
            "travel_time_periods", "units", "total_transfer_cost_toman",
        ]),
        ("demand_outcomes.csv", [x.model_dump(mode="json") for x in result.demand_outcomes], [
            "zone_id", "period", "demand_units", "served_units", "unmet_units", "unmet_penalty_toman",
        ]),
        ("inventory_balances.csv", [x.model_dump(mode="json") for x in result.inventory_balances], [
            "zone_id", "period", "opening_inventory", "inbound_units", "served_demand_units",
            "outbound_units", "closing_inventory",
        ]),
    ]
    for filename, rows, fields in export_sets:
        with (args.output_dir / filename).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    report = [
        "# MEPO 0.12 — Geographic Rebalancing Plan", "",
        f"- Scenario: `{scenario.scenario_id}`", f"- Status: `{result.status}`",
        f"- Objective cost: {result.objective_cost_toman:,.0f} Toman" if result.objective_cost_toman is not None else "- Objective cost: unavailable",
        f"- Transfer cost: {result.total_transfer_cost_toman:,.0f} Toman",
        f"- Unmet penalty: {result.total_unmet_penalty_toman:,.0f} Toman",
        f"- Holding cost: {result.total_holding_cost_toman:,.0f} Toman",
        f"- Unmet units: {result.total_unmet_units}",
        f"- Units in transit at horizon: {result.units_in_transit_at_horizon}",
        "", "## Transfer decisions", "",
        "| Lane | Departure | Arrival | Units | Transfer cost (Toman) |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in result.transfer_decisions:
        report.append(
            f"| {row.lane_id} | {row.departure_period} | {row.arrival_period} "
            f"| {row.units} | {row.total_transfer_cost_toman:,.0f} |"
        )
    report += [
        "", "## Interpretation boundary", "",
        "This is an aggregate zone-period inventory flow plan. It does not assign individual physical asset IDs, route vehicles, schedule drivers, model congestion, or certify actual transfer feasibility. All scenario values must be grounded in documented data before operational use.",
        "", "## Solver metadata", "", "```json",
        json.dumps(result.run_metadata, indent=2, ensure_ascii=False), "```",
    ]
    (args.output_dir / "geographic_rebalancing_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Scenario={scenario.scenario_id}; status={result.status}")
    print(f"Objective cost={result.objective_cost_toman}")
    print(f"Transfer decisions={len(result.transfer_decisions)}; unmet units={result.total_unmet_units}")
    print(f"Wrote outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
