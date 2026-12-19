"""Build the clearly synthetic 90-day MEPO 0.3 portfolio example."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
H = 90

bilirubin = {
    "segment_id": "bilirubin_central",
    "equipment_category": "bilirubin_device",
    "location_id": "central",
    "initial_owned_units": 1,
    "max_new_purchase_units": 3,
    "acquisition_cost_per_unit_toman": 18_000_000,
    "purchase_lead_days": 0,
    "useful_life_days": 1825,
    "terminal_residual_value_per_new_unit_toman": 12_000_000,
    "fixed_owned_cost_per_unit_per_day_toman": 15_000,
    "maintenance_unavailable_owned_units_by_day": [0] * H,
    "third_party_capacity_by_day": [2] * H,
    "commission_rate": 0.15,
}

bed = {
    "segment_id": "hospital_bed_central",
    "equipment_category": "hospital_bed",
    "location_id": "central",
    "initial_owned_units": 0,
    "max_new_purchase_units": 2,
    "acquisition_cost_per_unit_toman": 35_000_000,
    "purchase_lead_days": 10,
    "useful_life_days": 2190,
    "terminal_residual_value_per_new_unit_toman": 20_000_000,
    "fixed_owned_cost_per_unit_per_day_toman": 25_000,
    "maintenance_unavailable_owned_units_by_day": [0] * H,
    "third_party_capacity_by_day": [1] * H,
    "commission_rate": 0.15,
}

cohorts = []
for i, start in enumerate([1, 8, 15, 23, 32, 42, 56, 71], start=1):
    cohorts.append({
        "cohort_id": f"BIL-OWN-{i:02d}",
        "segment_id": "bilirubin_central",
        "channel": "owned_listing",
        "demand_units": 2,
        "start_day": start,
        "return_day_exclusive": start + 4,
        "asset_release_day_exclusive": start + 4,
        "rental_amount_per_unit_toman": 1_200_000,
        "delivery_fee_collected_per_unit_toman": 130_000,
        "logistics_cost_per_unit_toman": 140_000,
        "platform_service_cost_per_unit_toman": 80_000,
        "expected_risk_cost_per_unit_toman": 20_000,
        "minimum_fulfilment_rate": 0.0,
    })

cohorts.extend([
    {
        "cohort_id": "BIL-3P-01",
        "segment_id": "bilirubin_central",
        "channel": "third_party_listing",
        "demand_units": 2,
        "start_day": 3,
        "return_day_exclusive": 7,
        "asset_release_day_exclusive": 7,
        "rental_amount_per_unit_toman": 800_000,
        "delivery_fee_collected_per_unit_toman": 130_000,
        "logistics_cost_per_unit_toman": 140_000,
        "platform_service_cost_per_unit_toman": 20_000,
        "expected_risk_cost_per_unit_toman": 10_000,
        "minimum_fulfilment_rate": 0.0,
    },
    {
        "cohort_id": "BIL-3P-02",
        "segment_id": "bilirubin_central",
        "channel": "third_party_listing",
        "demand_units": 1,
        "start_day": 20,
        "return_day_exclusive": 25,
        "asset_release_day_exclusive": 25,
        "rental_amount_per_unit_toman": 900_000,
        "delivery_fee_collected_per_unit_toman": 130_000,
        "logistics_cost_per_unit_toman": 140_000,
        "platform_service_cost_per_unit_toman": 20_000,
        "expected_risk_cost_per_unit_toman": 10_000,
        "minimum_fulfilment_rate": 0.0,
    },
    {
        "cohort_id": "BED-OWN-01",
        "segment_id": "hospital_bed_central",
        "channel": "owned_listing",
        "demand_units": 1,
        "start_day": 15,
        "return_day_exclusive": 25,
        "asset_release_day_exclusive": 25,
        "rental_amount_per_unit_toman": 2_500_000,
        "delivery_fee_collected_per_unit_toman": 200_000,
        "logistics_cost_per_unit_toman": 260_000,
        "platform_service_cost_per_unit_toman": 150_000,
        "expected_risk_cost_per_unit_toman": 50_000,
        "minimum_fulfilment_rate": 0.0,
    },
    {
        "cohort_id": "BED-3P-01",
        "segment_id": "hospital_bed_central",
        "channel": "third_party_listing",
        "demand_units": 1,
        "start_day": 5,
        "return_day_exclusive": 15,
        "asset_release_day_exclusive": 15,
        "rental_amount_per_unit_toman": 1_900_000,
        "delivery_fee_collected_per_unit_toman": 200_000,
        "logistics_cost_per_unit_toman": 260_000,
        "platform_service_cost_per_unit_toman": 30_000,
        "expected_risk_cost_per_unit_toman": 20_000,
        "minimum_fulfilment_rate": 0.0,
    },
])

scenario = {
    "scenario_id": "synthetic_90_day_owned_vs_marketplace_portfolio",
    "currency": "TOMAN",
    "horizon_days": H,
    "annual_discount_rate": 0.30,
    "capital_budget_toman": 25_000_000,
    "payment_processor_fee_rate": 0.008,
    "delivery_fee_treatment": "gross_principal",
    "data_provenance": "synthetic",
    "data_provenance_note": "Synthetic software-test scenario; no figure is a market estimate or recommendation.",
    "segments": [bilirubin, bed],
    "demand_cohorts": cohorts,
}

out = Path(__file__).with_name("toy_portfolio_scenario.json")
out.write_text(json.dumps(scenario, indent=2), encoding="utf-8")
print(out)
