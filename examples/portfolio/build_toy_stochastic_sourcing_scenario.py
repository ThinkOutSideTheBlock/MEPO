"""Build the deterministic synthetic MEPO 0.8 distributionally robust sourcing example."""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
H = 21

segments = [
    {
        "segment_id": "bilirubin_central",
        "equipment_category": "bilirubin_device",
        "location_id": "central",
        "initial_owned_units": 1,
        "max_new_purchase_units": 2,
        "acquisition_cost_per_unit_toman": 8_000_000,
        "purchase_lead_days": 0,
        "useful_life_days": 1825,
        "terminal_residual_value_per_new_unit_toman": 6_000_000,
        "fixed_owned_cost_per_unit_per_day_toman": 15_000,
        "maintenance_unavailable_owned_units_by_day": [0] * H,
        "commission_rate": 0.15,
    },
    {
        "segment_id": "hospital_bed_central",
        "equipment_category": "hospital_bed",
        "location_id": "central",
        "initial_owned_units": 0,
        "max_new_purchase_units": 2,
        "acquisition_cost_per_unit_toman": 12_000_000,
        "purchase_lead_days": 4,
        "useful_life_days": 2190,
        "terminal_residual_value_per_new_unit_toman": 9_000_000,
        "fixed_owned_cost_per_unit_per_day_toman": 25_000,
        "maintenance_unavailable_owned_units_by_day": [0] * H,
        "commission_rate": 0.15,
    },
]

state_specs = [
    ("optimistic_supply", 0.25, 3, 2, 1.35, 1.75),
    ("base_supply", 0.50, 2, 1, 1.15, 1.45),
    ("constrained_supply", 0.25, 0, 0, 0.95, 1.20),
]

states = []
for state_id, probability, bilirubin_capacity, bed_capacity, demand_factor, price_factor in state_specs:
    capacity = [
        {"segment_id": "bilirubin_central", "available_units_by_day": [bilirubin_capacity] * H},
        {"segment_id": "hospital_bed_central", "available_units_by_day": [bed_capacity] * H},
    ]
    cohorts = []
    for seg_id, units_base, rental_base, delivery, logistics, service, risk, release, returns in [
        ("bilirubin_central", 2, 1_350_000, 120_000, 82_000, 32_000, 18_000, 8, 7),
        ("hospital_bed_central", 1, 1_750_000, 180_000, 125_000, 45_000, 25_000, 11, 10),
    ]:
        for period, start_day in enumerate((1, 8), start=1):
            multiplier = demand_factor if period == 1 else max(0.7, demand_factor - 0.1)
            demand = max(1, round(units_base * multiplier))
            cohorts.append({
                "cohort_id": f"{seg_id}-owned-p{period}",
                "segment_id": seg_id,
                "channel": "owned_listing",
                "demand_units": demand,
                "start_day": start_day,
                "return_day_exclusive": min(H + 1, start_day + returns - 1),
                "asset_release_day_exclusive": min(H + 1, start_day + release - 1),
                "rental_amount_per_unit_toman": round(rental_base * price_factor),
                "delivery_fee_collected_per_unit_toman": delivery,
                "logistics_cost_per_unit_toman": logistics,
                "platform_service_cost_per_unit_toman": service,
                "expected_risk_cost_per_unit_toman": risk,
                "minimum_fulfilment_rate": 0.0,
            })
            cohorts.append({
                "cohort_id": f"{seg_id}-third-party-p{period}",
                "segment_id": seg_id,
                "channel": "third_party_listing",
                "demand_units": max(1, round((units_base + 1) * multiplier)),
                "start_day": start_day,
                "return_day_exclusive": min(H + 1, start_day + returns - 1),
                "asset_release_day_exclusive": min(H + 1, start_day + release - 1),
                "rental_amount_per_unit_toman": round(rental_base * 0.78 * price_factor),
                "delivery_fee_collected_per_unit_toman": delivery,
                "logistics_cost_per_unit_toman": logistics,
                "platform_service_cost_per_unit_toman": round(service * 0.8),
                "expected_risk_cost_per_unit_toman": round(risk * 0.9),
                "minimum_fulfilment_rate": 0.0,
            })
    ambiguity_half_width = 0.10 if probability >= 0.5 else 0.10
    states.append({
        "state_id": state_id,
        "probability": probability,
        "probability_lower_bound": max(0.0, probability - ambiguity_half_width),
        "probability_upper_bound": min(1.0, probability + ambiguity_half_width),
        "third_party_capacity": capacity,
        "demand_cohorts": cohorts,
    })

payload = {
    "scenario_id": "synthetic_21_day_integrated_sourcing_demo",
    "horizon_days": H,
    "annual_discount_rate": 0.30,
    "capital_budget_toman": 30_000_000,
    "payment_processor_fee_rate": 0.008,
    "delivery_fee_treatment": "gross_principal",
    "data_provenance": "synthetic",
    "data_provenance_note": "Deterministic synthetic stress states for software validation; not observed demand, supplier capacity, prices, costs, or an investment recommendation.",
    "risk_aversion_weight": 0.20,
    "shortfall_target_npv_toman": 5_000_000.0,
    "cvar_confidence_level": 0.90,
    "minimum_system_fulfilment_rate": 0.30,
    "chance_constraint_epsilon": 0.35,
    "segments": segments,
    "uncertainty_states": states,
}

path = HERE / "stochastic_sourcing_scenario.json"
path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(path)
