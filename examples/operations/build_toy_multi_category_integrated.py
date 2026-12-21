"""Build a synthetic two-category shared-fleet integrated operations fixture."""
from __future__ import annotations

from pathlib import Path

from mepo.operations.integrated import IntegratedOperationsScenario


def build_scenario() -> IntegratedOperationsScenario:
    categories = ["oxygen_concentrator", "wheelchair"]
    zones = [
        {"zone_id": "ZONE-A", "x_km": 1.0, "y_km": 0.0},
        {"zone_id": "ZONE-B", "x_km": 4.0, "y_km": 0.0},
    ]
    assets = [
        {
            "asset_id": "OXY-001", "equipment_category": "oxygen_concentrator",
            "initial_zone_id": "ZONE-A", "channel": "owned_listing", "owner_id": None,
            "platform_net_contribution_per_rental_toman": 0.0,
            "transfer_authorized": True, "vehicle_load_units": 1.0,
            "vehicle_load_weight_kg": 8.0, "vehicle_load_volume_m3": 0.45,
        },
        {
            "asset_id": "WCH-001", "equipment_category": "wheelchair",
            "initial_zone_id": "ZONE-A", "channel": "owned_listing", "owner_id": None,
            "platform_net_contribution_per_rental_toman": 0.0,
            "transfer_authorized": True, "vehicle_load_units": 1.0,
            "vehicle_load_weight_kg": 5.0, "vehicle_load_volume_m3": 0.35,
        },
    ]
    demand = []
    for category in categories:
        for zone in ("ZONE-A", "ZONE-B"):
            for period in (1, 2):
                demand.append({
                    "equipment_category": category,
                    "zone_id": zone,
                    "period": period,
                    "demand_units": int(zone == "ZONE-B" and period == 2),
                    "unmet_penalty_per_unit_toman": 2_000_000.0,
                    "rental_duration_periods": 1,
                })
    return IntegratedOperationsScenario.model_validate({
        "scenario_id": "synthetic_two_category_shared_fleet_0_16",
        "equipment_categories": categories,
        "horizon_periods": 2,
        "period_hours": 24.0,
        "initial_inventory_by_zone": {"ZONE-A": 2, "ZONE-B": 0},
        "initial_inventory_by_category_zone": {
            "oxygen_concentrator": {"ZONE-A": 1, "ZONE-B": 0},
            "wheelchair": {"ZONE-A": 1, "ZONE-B": 0},
        },
        "zones": zones,
        "lanes": [{
            "lane_id": "A-TO-B", "origin_zone_id": "ZONE-A", "destination_zone_id": "ZONE-B",
            "travel_time_hours": 1.0, "max_units_per_period": 2,
            "pickup_service_min": 10.0, "delivery_service_min": 15.0,
            "non_vehicle_transfer_cost_per_asset_toman": 100_000.0,
        }],
        "assets": assets,
        "demand": demand,
        "vehicles": [{
            "vehicle_id": "MIXED-VAN-01", "capacity_units": 2.0,
            "shift_start_min": 480.0, "shift_end_min": 1080.0,
            "fixed_activation_cost_toman": 100_000.0,
            "cost_per_km_toman": 10_000.0,
            "driver_cost_per_hour_toman": 50_000.0,
            "max_payload_weight_kg": 20.0,
            "max_payload_volume_m3": 1.0,
            "supported_equipment_categories": categories,
        }],
        "depot": {"location_id": "DEPOT", "x_km": 0.0, "y_km": 0.0},
        "average_vehicle_speed_kmh": 30.0,
        "capital_budget_toman": 0.0,
        "owner_transfer_capacity_per_period": {},
        "max_movement_options_per_period": 4,
        "max_moves_per_route": 2,
        "time_limit_seconds": 30.0,
        "mip_rel_gap": 0.0,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic two-category shared-fleet fixture. Not observed demand, fleet capacity or costs.",
        "travel_matrix": {
            "DEPOT": {
                "ZONE-A": {"distance_km": 1.0, "travel_min": 6.0},
                "ZONE-B": {"distance_km": 4.0, "travel_min": 24.0},
            },
            "ZONE-A": {
                "DEPOT": {"distance_km": 1.0, "travel_min": 6.0},
                "ZONE-B": {"distance_km": 3.0, "travel_min": 60.0},
            },
            "ZONE-B": {
                "DEPOT": {"distance_km": 4.0, "travel_min": 24.0},
                "ZONE-A": {"distance_km": 3.0, "travel_min": 60.0},
            },
        },
    })


def main() -> None:
    scenario = build_scenario()
    output = Path("data/synthetic/integrated/integrated_operations_scenario_0_16.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {output}; provenance=synthetic; categories={len(scenario.equipment_categories)}; "
        f"assets={len(scenario.assets)}; vehicles={len(scenario.vehicles)}"
    )


if __name__ == "__main__":
    main()
