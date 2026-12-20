# MEPO Simulation Module

The event-driven simulation layer is analytical, not a production booking/inventory service.

## Current model: 0.10.0

The simulator supports:

- piecewise-constant non-homogeneous Poisson arrivals using normalized hourly and weekday profiles;
- explicit calendar weekday anchoring shared across demand segments;
- fixed Listing choice and a no-purchase outside option;
- owner response, acceptance and fulfilment events;
- stable physical asset IDs that may be shared across Listings without double-renting a device;
- owner-wide concurrent capacity ceilings across third-party Listings;
- rental duration, extensions, return, cleaning and maintenance downtime;
- common-random-number comparison across policies with identical arrival processes;
- per-Listing and per-physical-asset results, plus temporal arrival profiles.

## Capacity interpretation

`SimulationListing.physical_asset_ids` optionally maps a Listing to stable device IDs. If omitted, the engine creates independent Listing-scoped synthetic IDs, so no cross-Listing deduplication is possible. Reused IDs must retain the same channel, owner and service segment. `capacity_units` must equal the number of explicit IDs.

`SupplierReliabilityPolicy.shared_capacity_units` is an optional owner-wide concurrent ceiling. If omitted, it defaults to the count of distinct physical assets registered across that owner's Listings. A lower value caps the number of concurrently committed rentals across Listings. Physical asset pool exhaustion and owner ceiling exhaustion are separate failure counters.

System-wide physical utilization uses unique asset IDs. Per-Listing utilization remains an attribution and is not additive where assets are shared.

## Arrival process

For each segment, the intensity is `arrivals_per_day / 24 * hourly_multiplier[hour] * weekday_multiplier[weekday]`. The 24 hourly multipliers and seven weekday multipliers must each have arithmetic mean 1. The calendar anchor is Monday=0 through Sunday=6 and is common across all segments. The implementation samples a Poisson count in each hour bin and uniform within-bin times, exact for the piecewise-constant intensity. It is not a self-exciting or correlated-burst process.

## Inputs and outputs

See `data/templates/simulation/README_FA.md`, `docs/MEPO_0.10_SHARED_ASSETS_AND_TEMPORAL_DEMAND.md` and `docs/MEPO_0.10_TEAM_DATA_HANDOFF_FA.md`.

The CSV assembler produces the canonical Pydantic config. The JSON CLI writes aggregate metrics, per-Listing aggregates, per-asset aggregates, temporal arrival profiles, replication results, and optional single-replication event log.
