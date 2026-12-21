# MEPO Simulation Module

The event-driven simulation layer is analytical, not a production booking, inventory, payment or dispatch service.

## Current model: 0.13.0

The simulator supports:

- piecewise-constant non-homogeneous Poisson arrivals using normalized hourly and weekday profiles;
- explicit calendar weekday anchoring and optional simulation start date;
- fixed Listing choice and a no-purchase outside option;
- owner response, acceptance and fulfilment events;
- stable physical asset IDs shared across Listings without double-renting a device;
- owner-wide concurrent capacity ceilings;
- parametric lognormal fallback rental duration, or Listing-level empirical Kaplan-Meier return-duration curves;
- explicit residual KM survival mass that holds the asset through the rest of the finite run rather than extrapolating beyond observed support;
- rental extensions only on parametric fallback duration (empirical durations already include observed extensions);
- cleaning and maintenance downtime;
- common-random-number comparison across policies;
- per-Listing, per-physical-asset and service-zone reporting;
- pre-scheduled transfers of identified physical assets between directed service-zone lanes, with asset lock at pickup-service start, actual departure after loading, service-complete arrival, in-transit unavailability, lane daily limits and cost attribution.

## Empirical calibration

`mepo.estimation.temporal.estimate_temporal_arrival_profiles` estimates hour and weekday main effects from demand request timestamps plus explicit local hourly exposure. Coverage is required; absent coverage is never interpreted as a zero count. Sparse cells are shrunk toward a neutral profile with a documented prior exposure. Profiles are descriptive and do not fit hour-by-weekday interactions, seasonality or burst processes.

`mepo.simulation.calibration.build_calibration_bundle` combines temporal profiles with grouped Kaplan-Meier estimates from 0.4 rental episodes. The history CLI records SHA-256 content hashes and row counts for all three de-identified input tables without persisting source paths. `apply_calibration_bundle` applies temporal profiles to segments matched by equipment category and service zone and KM duration profiles to Listings matched by category, zone and ownership channel. Synthetic and observed inputs result in `data_provenance='mixed'`.

KM curve event mass is sampled by survival drops. Any remaining KM survival at the observed support is not extrapolated. A draw in that residual mass makes the device unavailable for the rest of the simulation horizon and increments `rental_duration_tail_unresolved`. Competing terminal duration events are excluded from the simple KM fit and reported as exclusions. Informative censoring remains a limitation.

## Geography and calendar boundary

`SimulationSegment` identifies `equipment_category`, `service_zone_id` and optional `timezone_name`. Version 0.12 adds explicit directed transfer lanes, initial asset locations for multi-zone Listings, and pre-scheduled physical-asset movements. Version 0.13 adds the asset-level vehicle-routing adapter and a schedule that distinguishes pickup lock, actual vehicle departure and service-complete arrival. During pickup/loading the asset is reserved against new rentals; during travel it is unavailable in every zone; the destination Listing can use it only after unloading is complete. These are analytical schedules, not live dispatch decisions. The simulation clock still uses fixed 24-hour days; daylight-saving transitions are not simulated even though historical timestamps can be bucketed in IANA zones.

## CLI

Build a calibration bundle and optionally apply it to a prepared simulation config:

```bash
python -m examples.simulation.calibrate_from_history \
  --requests /path/to/demand_requests.csv \
  --temporal-coverage /path/to/temporal_hourly_coverage.csv \
  --rentals /path/to/rental_episodes.csv \
  --data-provenance observed \
  --provenance-note "Document source period, timezone, coverage and censoring rules" \
  --output-bundle /path/to/simulation_calibration_bundle.json
```

Apply to an existing config with `--config-input` and `--config-output`; use `--require-duration-profiles` only when every simulated category/zone/channel must have an observed KM profile. A non-converged temporal estimate is refused by default; `--allow-nonconverged-temporal` explicitly accepts it and is recorded in the config provenance note.

See `docs/MEPO_0.11_EMPIRICAL_SIMULATION_CALIBRATION.md` and `docs/MEPO_0.11_TEAM_DATA_HANDOFF_FA.md`.

## Geographic transfer inputs (0.12)

The optional CSV inputs are `transfer_lanes_template.csv`, `asset_initial_locations_template.csv`, and `scheduled_asset_transfers_template.csv`. Pass them to `examples.simulation.assemble_simulation_config` using `--transfer-lanes`, `--asset-initial-locations`, and `--scheduled-transfers`. Owner-borne transfer cost is only valid for a third-party-owned physical asset. A scheduled departure is checked again by the event engine; if the asset is rented or not at the lane origin at departure time, the move fails rather than teleporting the device.

The aggregate multi-zone MILP is separate. It plans interchangeable units for one equipment category per solve and does not assign physical IDs or route vehicles. Its scenario JSON lives under `data/templates/rebalancing/` and is run by `examples.operations.run_geographic_rebalancing`.

Historical actual transfers belong in `data/templates/estimation/asset_transfer_events_template.csv`. They are observations, while lanes and scheduled transfers are analyst-prepared scenario assumptions. See `docs/MEPO_0.12_GEOGRAPHIC_REBALANCING.md` and the Persian handoff.


## Asset-level vehicle routing (0.13)

The 0.12 aggregate MILP and the 0.13 asset-level route adapter are separate sequential models. The adapter maps fixed unit moves to unique physical assets, then routes paired pickup/delivery tasks with the homogeneous-fleet VRPTW solver. See `docs/MEPO_0.13_ASSET_LEVEL_VEHICLE_ROUTING.md`.

The exact simulator schedule carries three separate timestamps: `asset_lock_time_hours` (start of pickup/loading and rental reservation), `departure_time_hours` (vehicle departure after pickup service), and `planned_arrival_time_hours` (service-complete unloading at destination). The CSV template `scheduled_asset_transfers_template.csv` includes the optional lock timestamp. For 0.13 route outputs, it is populated.

The adapter supports one equipment category, 24-hour planning periods, a heterogeneous fleet, one route per vehicle per daily batch and at most nine physical transfers per batch. It does not support live dispatch, multiple vehicle trips per shift, reloads, breaks, cross-category shared capacity or time-dependent traffic.


## MEPO 0.17 schedule provenance

The current `scheduled_asset_transfers_template.csv` also accepts optional `vehicle_id`, `period` and `trip_number` fields so an integrated multi-trip plan can preserve which vehicle-day trip carries each physical asset. Legacy scheduled-transfer CSV headers from earlier versions remain accepted; those rows receive `vehicle_id=null`, `period=null` and `trip_number=1`. These are audit/provenance fields; the event simulator still checks asset location, availability and transfer timing independently.
