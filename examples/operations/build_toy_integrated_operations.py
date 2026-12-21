"""Build a synthetic integrated sourcing, inventory and routing fixture."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.operations.integrated import IntegratedOperationsScenario


def build_scenario() -> IntegratedOperationsScenario:
    return IntegratedOperationsScenario.model_validate({
        "scenario_id": "synthetic_integrated_two_zone_purchase_transfer_service_0_14",
        "equipment_category": "oxygen_concentrator",
        "horizon_periods": 2,
        "period_hours": 24,
        "initial_inventory_by_zone": {"ZONE-A": 1, "ZONE-B": 0},
        "zones": [
            {"zone_id": "ZONE-A", "x_km": 1.0, "y_km": 0.0},
            {"zone_id": "ZONE-B", "x_km": 4.0, "y_km": 0.0},
        ],
        "lanes": [{
            "lane_id": "A-TO-B", "origin_zone_id": "ZONE-A", "destination_zone_id": "ZONE-B",
            "travel_time_hours": 1.0, "max_units_per_period": 2,
            "pickup_service_min": 10.0, "delivery_service_min": 15.0,
            "non_vehicle_transfer_cost_per_asset_toman": 100_000,
        }],
        "assets": [
            {
                "asset_id": "OXY-OWNED-EXISTING-001", "equipment_category": "oxygen_concentrator",
                "initial_zone_id": "ZONE-A", "channel": "owned_listing", "owner_id": None,
                "platform_net_contribution_per_rental_toman": 0.0,
                "transfer_authorized": True, "vehicle_load_units": 1.0,
                "available_from_min": 0, "purchase_candidate": False,
                "available_from_period": 1, "purchase_cost_toman": 0,
            },
            {
                "asset_id": "OXY-OWNED-CANDIDATE-001", "equipment_category": "oxygen_concentrator",
                "initial_zone_id": "ZONE-B", "channel": "owned_listing", "owner_id": None,
                "platform_net_contribution_per_rental_toman": 0.0,
                "transfer_authorized": True, "vehicle_load_units": 1.0,
                "available_from_min": 0, "purchase_candidate": True,
                "available_from_period": 1, "purchase_cost_toman": 1_400_000,
            },
        ],
        "demand": [
            {"zone_id": "ZONE-A", "period": 1, "demand_units": 0,
             "unmet_penalty_per_unit_toman": 2_000_000, "rental_duration_periods": 1},
            {"zone_id": "ZONE-B", "period": 1, "demand_units": 0,
             "unmet_penalty_per_unit_toman": 2_000_000, "rental_duration_periods": 1},
            {"zone_id": "ZONE-A", "period": 2, "demand_units": 0,
             "unmet_penalty_per_unit_toman": 2_000_000, "rental_duration_periods": 1},
            {"zone_id": "ZONE-B", "period": 2, "demand_units": 1,
             "unmet_penalty_per_unit_toman": 2_000_000, "rental_duration_periods": 1},
        ],
        "vehicles": [{
            "vehicle_id": "VAN-01", "capacity_units": 2.0,
            "shift_start_min": 480, "shift_end_min": 1_080,
            "fixed_activation_cost_toman": 100_000,
            "cost_per_km_toman": 10_000,
            "driver_cost_per_hour_toman": 50_000,
        }],
        "depot": {"location_id": "DEPOT", "x_km": 0.0, "y_km": 0.0},
        "average_vehicle_speed_kmh": 30.0,
        "capital_budget_toman": 2_000_000,
        "owner_transfer_capacity_per_period": {},
        "max_movement_options_per_period": 8,
        "max_moves_per_route": 2,
        "time_limit_seconds": 30.0,
        "mip_rel_gap": 0.0,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic two-zone joint purchase/transfer/service fixture; not observed demand or cost data.",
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
    output = Path("data/synthetic/integrated/integrated_operations_scenario_0_14.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}; provenance=synthetic; assets={len(scenario.assets)}; periods={scenario.horizon_periods}")


if __name__ == "__main__":
    main()
