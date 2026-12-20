"""Build a synthetic two-zone, one-physical-asset transfer demo for MEPO 0.12."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from mepo.simulation.contracts import (
    AssetInitialLocation,
    EventSimulationConfig,
    ListingChoiceWeight,
    ScheduledAssetTransfer,
    SimulationListing,
    SimulationSegment,
    TransferLane,
)


def build_geographic_transfer_demo() -> EventSimulationConfig:
    common = dict(
        booking_lead_time_hours=18.0,
        supplier_response_cutoff_hours=2.0,
        no_purchase_probability=0.0,
        customer_cancel_probability=0.0,
        rental_duration_mean_days=1.0,
        rental_duration_cv=0.0,
        extension_probability=0.0,
        extension_days_min=1,
        extension_days_max=1,
        hourly_arrival_multipliers=[1.0] * 24,
        weekday_arrival_multipliers=[1.0] * 7,
        start_weekday_index=0,
    )
    return EventSimulationConfig(
        scenario_id="synthetic_two_zone_single_asset_transfer_0_12",
        policy_id="pre_scheduled_transfer",
        horizon_days=5,
        seed=20261220,
        simulation_start_date=date(2026, 1, 5),
        data_provenance="synthetic",
        data_provenance_note=(
            "Fully synthetic engineering demonstration. One indivisible owned asset is exposed "
            "through two zone-specific Listings; a pre-scheduled transfer moves it from A to B. "
            "Not observed demand, logistics cost, travel time or business performance."
        ),
        segments=[
            SimulationSegment(
                segment_id="category_A", equipment_category="oxygen_concentrator",
                service_zone_id="ZONE-A", timezone_name="Asia/Tehran",
                arrivals_per_day=1.2,
                listing_choices=[ListingChoiceWeight(listing_id="LIST-A", probability=1.0)],
                **common,
            ),
            SimulationSegment(
                segment_id="category_B", equipment_category="oxygen_concentrator",
                service_zone_id="ZONE-B", timezone_name="Asia/Tehran",
                arrivals_per_day=1.6,
                listing_choices=[ListingChoiceWeight(listing_id="LIST-B", probability=1.0)],
                **common,
            ),
        ],
        listings=[
            SimulationListing(
                listing_id="LIST-A", segment_id="category_A", channel="owned_listing",
                capacity_units=1, physical_asset_ids=["ASSET-SHARED-001"],
                rental_amount_per_rental_toman=450_000,
                delivery_fee_collected_toman=0,
                logistics_cost_per_rental_toman=70_000,
                platform_service_cost_per_rental_toman=30_000,
                expected_risk_cost_per_rental_toman=10_000,
                delivery_delay_min_hours=0, delivery_delay_mode_hours=0,
                delivery_delay_max_hours=0,
            ),
            SimulationListing(
                listing_id="LIST-B", segment_id="category_B", channel="owned_listing",
                capacity_units=1, physical_asset_ids=["ASSET-SHARED-001"],
                rental_amount_per_rental_toman=450_000,
                delivery_fee_collected_toman=0,
                logistics_cost_per_rental_toman=70_000,
                platform_service_cost_per_rental_toman=30_000,
                expected_risk_cost_per_rental_toman=10_000,
                delivery_delay_min_hours=0, delivery_delay_mode_hours=0,
                delivery_delay_max_hours=0,
            ),
        ],
        transfer_lanes=[TransferLane(
            lane_id="LANE-A-B", origin_zone_id="ZONE-A", destination_zone_id="ZONE-B",
            travel_time_hours=6.0, cost_per_asset_toman=120_000, max_units_per_day=1,
            cost_bearer="platform",
        )],
        asset_initial_locations=[AssetInitialLocation(asset_id="ASSET-SHARED-001", zone_id="ZONE-A")],
        scheduled_asset_transfers=[ScheduledAssetTransfer(
            transfer_id="MOVE-001", asset_id="ASSET-SHARED-001", lane_id="LANE-A-B",
            departure_time_hours=48.0,
        )],
    )


def main() -> None:
    config = build_geographic_transfer_demo()
    destination = Path("data/synthetic/simulation/geographic_transfer_demo_0_12.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(config.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {destination}; provenance=synthetic")


if __name__ == "__main__":
    main()
