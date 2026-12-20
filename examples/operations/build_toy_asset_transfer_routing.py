"""Build a synthetic aggregate-plan + physical-asset vehicle-routing fixture."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.operations.rebalancing import GeographicRebalancingScenario, solve_geographic_rebalancing
from mepo.operations.transfer_routing import AssetTransferRoutingScenario


def build_toy_scenario() -> AssetTransferRoutingScenario:
    rebalance = GeographicRebalancingScenario.model_validate({
        "scenario_id": "synthetic_oxygen_two_zone_rebalance_2d",
        "equipment_category": "oxygen_concentrator",
        "horizon_periods": 2,
        "period_hours": 24,
        "initial_inventory_by_zone": {"ZONE-A": 2, "ZONE-B": 0},
        "lanes": [{
            "lane_id": "A-TO-B", "origin_zone_id": "ZONE-A", "destination_zone_id": "ZONE-B",
            "travel_time_hours": 1.0, "cost_per_unit_toman": 180_000,
            "max_units_per_period": 2,
        }],
        "demand": [
            {"zone_id": zone, "period": period, "demand_units": demand,
             "unmet_penalty_per_unit_toman": 1_000_000}
            for zone, values in {"ZONE-A": [0, 0], "ZONE-B": [0, 2]}.items()
            for period, demand in enumerate(values, start=1)
        ],
        "holding_cost_per_unit_period_toman": 0,
    })
    aggregate_plan = solve_geographic_rebalancing(rebalance)
    if aggregate_plan.status != "optimal":
        raise RuntimeError(f"toy aggregate plan did not solve optimally: {aggregate_plan.status}")

    return AssetTransferRoutingScenario.model_validate({
        "scenario_id": "synthetic_asset_level_vehicle_routing_2d",
        "planning_start_date": "2026-01-05",
        "equipment_category": "oxygen_concentrator",
        "aggregate_plan": aggregate_plan.model_dump(mode="json"),
        "initial_inventory_by_zone": {"ZONE-A": 2, "ZONE-B": 0},
        "zones": [
            {"zone_id": "ZONE-A", "x_km": 1.0, "y_km": 0.0},
            {"zone_id": "ZONE-B", "x_km": 4.0, "y_km": 0.0},
        ],
        "lanes": [{
            "lane_id": "A-TO-B", "origin_zone_id": "ZONE-A", "destination_zone_id": "ZONE-B",
            "travel_time_hours": 1.0, "max_units_per_period": 2,
            "pickup_service_min": 10.0, "delivery_service_min": 15.0,
        }],
        "assets": [
            {
                "asset_id": "OXY-OWNED-001", "equipment_category": "oxygen_concentrator",
                "current_zone_id": "ZONE-A", "channel": "owned_listing", "owner_id": None,
                "transfer_authorized": True, "vehicle_load_units": 1.0,
                "available_from_min": 0,
            },
            {
                "asset_id": "OXY-3P-001", "equipment_category": "oxygen_concentrator",
                "current_zone_id": "ZONE-A", "channel": "third_party_listing", "owner_id": "OWNER-001",
                "transfer_authorized": True, "vehicle_load_units": 1.0,
                "available_from_min": 0,
            },
        ],
        "vehicles": [{
            "vehicle_id": "VAN-01", "capacity_units": 2.0,
            "shift_start_min": 480, "shift_end_min": 1_080,
            "fixed_activation_cost_toman": 250_000,
            "cost_per_km_toman": 15_000,
            "driver_cost_per_hour_toman": 120_000,
        }],
        "depot": {"location_id": "DEPOT", "x_km": 0.0, "y_km": 0.0},
        "average_vehicle_speed_kmh": 30.0,
        "asset_release_buffer_min": 5.0,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic two-zone demonstration; not an observed route or cost benchmark.",
        # Static directed road-time matrix. Arcs are intentionally asymmetric.
        "travel_matrix": {
            "DEPOT": {
                "ZONE-A": {"distance_km": 1.5, "travel_min": 8.0},
                "ZONE-B": {"distance_km": 4.5, "travel_min": 22.0},
            },
            "ZONE-A": {
                "DEPOT": {"distance_km": 1.5, "travel_min": 9.0},
                "ZONE-B": {"distance_km": 3.0, "travel_min": 60.0},
            },
            "ZONE-B": {
                "DEPOT": {"distance_km": 4.5, "travel_min": 24.0},
                "ZONE-A": {"distance_km": 3.0, "travel_min": 63.0},
            },
        },
    })


def main() -> None:
    scenario = build_toy_scenario()
    output = Path("data/synthetic/transfers/asset_transfer_routing_scenario_0_13.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}; provenance=synthetic; planned_moves={sum(x.units for x in scenario.aggregate_plan.transfer_decisions)}")


if __name__ == "__main__":
    main()
