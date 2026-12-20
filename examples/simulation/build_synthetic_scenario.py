"""Build a deterministic synthetic MEPO 0.11 event-simulation scenario."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from mepo.simulation.contracts import (
    EventSimulationConfig,
    ListingChoiceWeight,
    SimulationListing,
    SimulationSegment,
    SupplierReliabilityPolicy,
)


def build_synthetic_scenario(policy_id: str = "balanced_base") -> EventSimulationConfig:
    return EventSimulationConfig(
        scenario_id="synthetic_two_category_30_day_v1",
        policy_id=policy_id,
        horizon_days=30,
        seed=20261220,
        simulation_start_date=date(2026, 1, 5),
        annual_discount_rate=0.25,
        payment_processor_fee_rate=0.008,
        data_provenance="synthetic",
        data_provenance_note=(
            "Fully synthetic scenario for software verification only; not observed demand, "
            "supplier behavior, prices, costs or market forecasts."
        ),
        segments=[
            SimulationSegment(
                segment_id="ventilator_tehran",
                equipment_category="ventilator",
                service_zone_id="tehran-central",
                timezone_name="Asia/Tehran",
                arrivals_per_day=5.0,
                booking_lead_time_hours=30.0,
                supplier_response_cutoff_hours=4.0,
                no_purchase_probability=0.12,
                listing_choices=[
                    ListingChoiceWeight(listing_id="OWN-VENT-01", probability=0.35),
                    ListingChoiceWeight(listing_id="3P-VENT-A", probability=0.28),
                    ListingChoiceWeight(listing_id="3P-VENT-B", probability=0.25),
                ],
                customer_cancel_probability=0.08,
                rental_duration_mean_days=4.5,
                rental_duration_cv=0.45,
                extension_probability=0.0,
                extension_days_min=1,
                extension_days_max=3,
                customer_service_tolerance_hours=3.0,
                hourly_arrival_multipliers=[0.5] * 6 + [1.0] * 6 + [1.5] * 6 + [1.0] * 6,
                weekday_arrival_multipliers=[0.9, 1.0, 1.0, 1.0, 1.0, 1.1, 1.0],
                start_weekday_index=0,
            ),
            SimulationSegment(
                segment_id="hospital_bed_tehran",
                equipment_category="hospital_bed",
                service_zone_id="tehran-central",
                timezone_name="Asia/Tehran",
                arrivals_per_day=3.0,
                booking_lead_time_hours=24.0,
                supplier_response_cutoff_hours=3.0,
                no_purchase_probability=0.20,
                listing_choices=[
                    ListingChoiceWeight(listing_id="OWN-BED-01", probability=0.35),
                    ListingChoiceWeight(listing_id="3P-BED-A", probability=0.45),
                ],
                customer_cancel_probability=0.06,
                rental_duration_mean_days=7.0,
                rental_duration_cv=0.35,
                extension_probability=0.22,
                extension_days_min=1,
                extension_days_max=4,
                customer_service_tolerance_hours=4.0,
                hourly_arrival_multipliers=[0.5] * 6 + [1.0] * 6 + [1.5] * 6 + [1.0] * 6,
                weekday_arrival_multipliers=[0.9, 1.0, 1.0, 1.0, 1.0, 1.1, 1.0],
                start_weekday_index=0,
            ),
        ],
        listings=[
            SimulationListing(
                listing_id="OWN-VENT-01", segment_id="ventilator_tehran", channel="owned_listing",
                capacity_units=3, rental_amount_per_rental_toman=2_800_000,
                delivery_fee_collected_toman=250_000, logistics_cost_per_rental_toman=180_000,
                platform_service_cost_per_rental_toman=90_000, expected_risk_cost_per_rental_toman=70_000,
                delivery_delay_min_hours=0.5, delivery_delay_mode_hours=1.0, delivery_delay_max_hours=3.0,
                rental_duration_km_curve=[
                    {"duration_days": 2.0, "survival_probability": 0.68},
                    {"duration_days": 4.0, "survival_probability": 0.34},
                    {"duration_days": 7.0, "survival_probability": 0.16},
                ],
                duration_profile_source_note="Synthetic KM curve for 0.11 integration testing only; not observed rental history.",
                cleaning_hours=2.0, maintenance_probability=0.10,
                maintenance_downtime_min_hours=12.0, maintenance_downtime_max_hours=48.0,
            ),
            SimulationListing(
                listing_id="3P-VENT-A", segment_id="ventilator_tehran", channel="third_party_listing",
                owner_id="OWNER-A", capacity_units=2, rental_amount_per_rental_toman=3_000_000,
                delivery_fee_collected_toman=250_000, logistics_cost_per_rental_toman=180_000,
                platform_service_cost_per_rental_toman=100_000, expected_risk_cost_per_rental_toman=80_000,
                commission_rate=0.18, cleaning_hours=3.0, maintenance_probability=0.08,
                maintenance_downtime_min_hours=12.0, maintenance_downtime_max_hours=36.0,
            ),
            SimulationListing(
                listing_id="3P-VENT-B", segment_id="ventilator_tehran", channel="third_party_listing",
                owner_id="OWNER-B", capacity_units=2, rental_amount_per_rental_toman=2_900_000,
                delivery_fee_collected_toman=250_000, logistics_cost_per_rental_toman=185_000,
                platform_service_cost_per_rental_toman=105_000, expected_risk_cost_per_rental_toman=90_000,
                commission_rate=0.16, cleaning_hours=3.0, maintenance_probability=0.10,
                maintenance_downtime_min_hours=18.0, maintenance_downtime_max_hours=48.0,
            ),
            SimulationListing(
                listing_id="OWN-BED-01", segment_id="hospital_bed_tehran", channel="owned_listing",
                capacity_units=4, rental_amount_per_rental_toman=1_600_000,
                delivery_fee_collected_toman=200_000, logistics_cost_per_rental_toman=150_000,
                platform_service_cost_per_rental_toman=70_000, expected_risk_cost_per_rental_toman=50_000,
                delivery_delay_min_hours=0.5, delivery_delay_mode_hours=1.5, delivery_delay_max_hours=4.0,
                cleaning_hours=2.0, maintenance_probability=0.12,
                maintenance_downtime_min_hours=12.0, maintenance_downtime_max_hours=36.0,
            ),
            SimulationListing(
                listing_id="3P-BED-A", segment_id="hospital_bed_tehran", channel="third_party_listing",
                owner_id="OWNER-A", capacity_units=4, rental_amount_per_rental_toman=1_750_000,
                delivery_fee_collected_toman=200_000, logistics_cost_per_rental_toman=150_000,
                platform_service_cost_per_rental_toman=75_000, expected_risk_cost_per_rental_toman=55_000,
                commission_rate=0.18, cleaning_hours=2.5, maintenance_probability=0.10,
                maintenance_downtime_min_hours=12.0, maintenance_downtime_max_hours=36.0,
            ),
        ],
        supplier_policies=[
            SupplierReliabilityPolicy(
                owner_id="OWNER-A", shared_capacity_units=4, response_probability=0.86,
                response_latency_min_hours=0.1, response_latency_mode_hours=0.8,
                response_latency_max_hours=4.0, acceptance_probability_given_response=0.78,
                fulfilment_probability_given_acceptance=0.94,
                delivery_delay_min_hours=0.5, delivery_delay_mode_hours=1.5,
                delivery_delay_max_hours=5.0,
            ),
            SupplierReliabilityPolicy(
                owner_id="OWNER-B", response_probability=0.74,
                response_latency_min_hours=0.2, response_latency_mode_hours=1.5,
                response_latency_max_hours=5.0, acceptance_probability_given_response=0.68,
                fulfilment_probability_given_acceptance=0.88,
                delivery_delay_min_hours=1.0, delivery_delay_mode_hours=2.5,
                delivery_delay_max_hours=7.0,
            ),
        ],
    )


def main() -> None:
    config = build_synthetic_scenario()
    destination = Path("data/synthetic/simulation/event_simulation_scenario_0_11.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(config.model_dump_json(indent=2), encoding="utf-8")
    print(f"Wrote {destination}")


if __name__ == "__main__":
    main()
