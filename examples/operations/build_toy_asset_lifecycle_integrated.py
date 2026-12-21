"""Build a synthetic owned-vs-third-party purchase comparison with lifecycle costs."""
from __future__ import annotations

from pathlib import Path

from mepo.operations.integrated import IntegratedOperationsScenario


def build_scenario() -> IntegratedOperationsScenario:
    profile = {
        "asset_id": "OXY-OWNED-CANDIDATE-001",
        "acquisition_cost_toman": 1_400_000.0,
        "installation_commissioning_cost_toman": 100_000.0,
        "useful_life_months": 60,
        "residual_value_toman": 100_000.0,
        "annual_discount_rate": 0.25,
        "planned_maintenance_cost_per_month_toman": 30_000.0,
        "expected_repair_cost_per_month_toman": 15_000.0,
        "insurance_cost_per_month_toman": 5_000.0,
        "expected_downtime_hours_per_month": 6.0,
        "downtime_opportunity_cost_per_hour_toman": 1_000.0,
        "end_of_life_disposal_cost_toman": 10_000.0,
    }
    return IntegratedOperationsScenario.model_validate({
        "scenario_id": "synthetic_lifecycle_owned_vs_3p_0_18",
        "equipment_category": "oxygen_concentrator",
        "horizon_periods": 2,
        "period_hours": 24.0,
        "initial_inventory_by_zone": {"ZONE-A": 0, "ZONE-B": 1},
        "zones": [
            {"zone_id": "ZONE-A", "x_km": 1.0, "y_km": 0.0},
            {"zone_id": "ZONE-B", "x_km": 4.0, "y_km": 0.0},
        ],
        "lanes": [],
        "assets": [
            {
                "asset_id": "OXY-3P-EXISTING-001", "equipment_category": "oxygen_concentrator",
                "initial_zone_id": "ZONE-B", "channel": "third_party_listing", "owner_id": "OWNER-1",
                "platform_net_contribution_per_rental_toman": 100_000.0,
                "transfer_authorized": False, "vehicle_load_units": 1.0,
            },
            {
                "asset_id": "OXY-OWNED-CANDIDATE-001", "equipment_category": "oxygen_concentrator",
                "initial_zone_id": "ZONE-B", "channel": "owned_listing", "owner_id": None,
                "platform_net_contribution_per_rental_toman": 450_000.0,
                "transfer_authorized": True, "vehicle_load_units": 1.0,
                "vehicle_load_weight_kg": 12.0, "vehicle_load_volume_m3": 0.25,
                "purchase_candidate": True, "available_from_period": 1,
                "purchase_cost_toman": 1_400_000.0,
            },
        ],
        "demand": [
            {
                "zone_id": zone, "period": period,
                "demand_units": 1 if (zone, period) == ("ZONE-B", 1) else 0,
                "unmet_penalty_per_unit_toman": 2_000_000.0,
                "rental_duration_periods": 1,
            }
            for period in (1, 2) for zone in ("ZONE-A", "ZONE-B")
        ],
        "vehicles": [{
            "vehicle_id": "VAN-01", "capacity_units": 2.0,
            "shift_start_min": 480.0, "shift_end_min": 1080.0,
            "fixed_activation_cost_toman": 100_000.0,
            "cost_per_km_toman": 10_000.0,
            "driver_cost_per_hour_toman": 50_000.0,
            "max_payload_weight_kg": 50.0,
            "max_payload_volume_m3": 2.0,
        }],
        "depot": {"location_id": "DEPOT", "x_km": 0.0, "y_km": 0.0},
        "average_vehicle_speed_kmh": 25.0,
        "capital_budget_toman": 1_500_000.0,
        "owner_transfer_capacity_per_period": {},
        "max_movement_options_per_period": 4,
        "max_moves_per_route": 1,
        "max_trips_per_vehicle_period": 1,
        "time_limit_seconds": 30.0,
        "mip_rel_gap": 0.0,
        "data_provenance": "synthetic",
        "data_provenance_note": "Synthetic asset lifecycle and owned-versus-third-party decision fixture. No observed operating data or investment recommendation.",
        "lifecycle_profiles": [profile],
    })


def main() -> None:
    scenario = build_scenario()
    output = Path("data/synthetic/integrated/integrated_lifecycle_scenario_0_18.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}; profiles={len(scenario.lifecycle_profiles)}; provenance=synthetic")


if __name__ == "__main__":
    main()
