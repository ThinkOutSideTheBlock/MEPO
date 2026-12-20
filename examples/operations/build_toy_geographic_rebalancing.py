"""Write a small synthetic multi-zone asset-rebalancing scenario."""
from __future__ import annotations

from pathlib import Path

from mepo.operations.rebalancing import GeographicRebalancingScenario


def build_toy_geographic_rebalancing() -> GeographicRebalancingScenario:
    demand_rows = []
    per_zone = {
        "ZONE-A": [(0, 900_000), (1, 900_000), (1, 900_000), (1, 900_000), (0, 900_000), (1, 900_000), (0, 900_000)],
        "ZONE-B": [(1, 900_000), (2, 900_000), (1, 900_000), (1, 900_000), (1, 900_000), (1, 900_000), (1, 900_000)],
        "ZONE-C": [(0, 1_100_000), (1, 1_100_000), (2, 1_100_000), (2, 1_100_000), (2, 1_100_000), (1, 1_100_000), (1, 1_100_000)],
    }
    for zone, rows in per_zone.items():
        for period, (units, penalty) in enumerate(rows, start=1):
            demand_rows.append({
                "zone_id": zone, "period": period, "demand_units": units,
                "unmet_penalty_per_unit_toman": penalty,
            })
    return GeographicRebalancingScenario(
        scenario_id="synthetic_three_zone_rebalance_7d",
        equipment_category="bilirubin_device",
        horizon_periods=7,
        period_hours=24,
        initial_inventory_by_zone={"ZONE-A": 6, "ZONE-B": 1, "ZONE-C": 0},
        lanes=[
            {
                "lane_id": "A-B", "origin_zone_id": "ZONE-A", "destination_zone_id": "ZONE-B",
                "travel_time_hours": 5.5, "cost_per_unit_toman": 180_000,
                "max_units_per_period": 2,
            },
            {
                "lane_id": "A-C", "origin_zone_id": "ZONE-A", "destination_zone_id": "ZONE-C",
                "travel_time_hours": 28, "cost_per_unit_toman": 420_000,
                "max_units_per_period": 2,
            },
            {
                "lane_id": "B-C", "origin_zone_id": "ZONE-B", "destination_zone_id": "ZONE-C",
                "travel_time_hours": 16, "cost_per_unit_toman": 250_000,
                "max_units_per_period": 1,
            },
        ],
        demand=demand_rows,
        holding_cost_per_unit_period_toman=12_000,
    )


def main() -> None:
    model = build_toy_geographic_rebalancing()
    path = Path("data/synthetic/rebalancing/geographic_rebalancing_scenario_0_12.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}; provenance=synthetic")


if __name__ == "__main__":
    main()
