# MEPO 0.10.0 — Shared Physical Assets and Time-Varying Demand

## Purpose and boundary

MEPO 0.10 extends the 0.9 discrete-event simulator in two structural areas that materially affect capacity realism:

1. one physical device may be represented by more than one customer-facing Listing, but it remains one indivisible resource;
2. arrival intensity may vary by hour of day and day of week while preserving a documented average daily arrival rate.

It also adds owner-wide concurrent capacity ceilings across all of an independent owner's Listings. The simulator remains an analytical research kernel, not a live reservation system, owner portal, payment service, inventory database or dispatch application.

## 1. Non-homogeneous Poisson arrivals

For segment \(s\), the base average demand rate is \(\lambda_s^{day}\) arrivals/day. At time \(t\), let \(h(t)\) be the hour-of-day and \(d(t)\) the weekday index (Monday=0 through Sunday=6). The intensity is:

\[
\lambda_s(t)=\frac{\lambda_s^{day}}{24}\,a_{s,h(t)}\,b_{s,d(t)}.
\]

The contract requires:

\[
\frac{1}{24}\sum_{h=0}^{23}a_{s,h}=1,
\qquad
\frac{1}{7}\sum_{d=0}^{6}b_{s,d}=1,
\qquad a_{s,h},b_{s,d}\ge 0.
\]

Therefore `arrivals_per_day` remains the expected average daily count across a complete seven-day cycle. The hourly and weekday factors redistribute that average; they do not rescale it. The simulation start weekday is explicit and must be identical across all segments so that cross-segment weekday reports share one calendar anchor. The clock is a fixed 24-hour-day simulation clock; daylight-saving transitions are not simulated internally. Timestamp data must be converted and normalized under a documented timezone/DST policy before calibration.

### Sampling method

The horizon is divided into one-hour bins. Within bin \(k\), the intensity is constant. The number of arrivals is sampled as a Poisson random variable with mean equal to the bin intensity times its duration (one hour); conditional arrival times are sampled uniformly within that bin. This is an exact construction for the stated piecewise-constant non-homogeneous Poisson process, up to floating-point representation.

This does **not** model self-exciting bursts, customer arrivals clustered around specific events, autocorrelation, holiday effects, weather effects or demand feedback from current availability. Those require additional data and process assumptions.

The replication report retains raw arrival counts by hour-of-day and weekday. Across replications, `hourly_arrival_aggregates` report mean counts per simulated day for each hour; `weekday_arrival_aggregates` report mean counts per occurrence of each weekday, avoiding bias from unequal weekday counts in a partial-week horizon. The report also includes `calendar_start_weekday_index` and `weekday_occurrence_counts`. If a weekday has zero occurrences in a short horizon, its summary mean is a placeholder zero and the occurrence count is zero; it is **unobserved**, not evidence of zero demand.

## 2. Physical asset identity across Listings

`SimulationListing.physical_asset_ids` is an optional ordered list of stable physical-unit identifiers. If provided:

- its length must equal `capacity_units`;
- IDs must be non-empty, canonical (no surrounding whitespace), and unique within that Listing;
- a repeated ID across Listings denotes the same physical device, not another capacity unit;
- all Listings referencing that asset must have the same channel, owner and service segment.

If the list is omitted, the engine creates deterministic synthetic unit IDs scoped to the Listing under the reserved `__mepo_synthetic_asset__:` prefix. This preserves 0.9 compatibility, but it does not deduplicate between Listings. Explicit input IDs cannot use this prefix. Outputs label each ID source as `provided` or `synthetic_listing_scoped`; never interpret synthetic IDs as observed asset identity. Analysts should only leave IDs blank when there is no reliable cross-listing physical-asset mapping.

The engine maintains one `asset_free_at` clock per distinct physical asset ID. A successful rental reserves that asset through rental duration, extension, cleaning and maintenance downtime. A second Listing referencing the same asset cannot rent it during that interval.

### Reporting semantics

- `unique_physical_assets` counts distinct IDs, not the sum of Listing capacities.
- System-wide `rental_asset_utilization` divides rental occupancy by distinct physical-asset-hours.
- `per_asset` reports each physical asset once, including all Listing IDs that expose it.
- Per-Listing utilization remains an attribution to that Listing. Its denominator is the Listing's declared capacity-hours. When two Listings share one physical asset, their denominators overlap; do not sum per-Listing utilizations or interpret the sum as system utilization.

## 3. Owner-wide shared capacity

`SupplierReliabilityPolicy.shared_capacity_units` optionally sets the maximum number of the owner's third-party units that may be concurrently committed across all their Listings.

- If the field is omitted, its effective value is the number of distinct physical assets registered across all third-party Listings for that owner.
- It may be lower than the number of registered assets, representing an operational or contractual ceiling.
- It may not exceed the count of distinct registered assets.
- It applies across all third-party Listings belonging to that owner, including across service segments. This assumes the owner-wide concurrent-capacity unit is operationally comparable across those Listings; if categories use incompatible capacity units, do not impose one shared numeric ceiling without first defining a common operational unit. Asset identity itself cannot be mapped across service segments.

At a delivery attempt, the simulator must find both an available physical asset from the selected Listing and an available owner-wide capacity slot. It does not substitute another Listing. Failure classification is explicit:

- `third_party_asset_pool_failures`: the selected Listing's referenced physical assets are busy;
- `third_party_owner_shared_capacity_failures`: a physical unit is available but the owner-wide concurrent ceiling is full;
- `third_party_capacity_failures`: the sum of those two third-party capacity failure types.

The owner-wide slot is held from successful delivery through rental duration, cleaning and post-return maintenance downtime. A supplier acceptance that has not yet reached delivery remains an accepted/pending event; it does not reserve a physical device in this version. Over-acceptance that later encounters a full capacity pool is reported as a capacity failure, not silently reassigned.

`owner_shared_capacity_utilization` uses occupied owner-capacity unit-hours divided by owner shared-capacity unit-hours. It is not the supplier's acceptance rate or a measure of willingness to participate.

## 4. Policy comparison and common random numbers

For common-random-number comparison, all policies must have identical:

- horizon length;
- segment IDs and `arrivals_per_day`;
- hourly and weekday multiplier arrays;
- `start_weekday_index`.

The request stream is generated from stable per-segment random streams; request-specific random marks remain stable across policies. Policies may change listing capacity or economics, but an arrival-process change is not an allowed hidden policy change in the same comparison.

## 5. CSV inputs

The analyst-facing files remain under `data/templates/simulation/`.

### `segment_process_template.csv`

Adds:

- `hourly_arrival_multipliers_json`: JSON array of 24 non-negative numbers, mean exactly 1 (within validation tolerance), ordered 00:00–23:00;
- `weekday_arrival_multipliers_json`: JSON array of seven non-negative numbers, mean 1, ordered Monday–Sunday;
- `start_weekday_index`: Monday=0 ... Sunday=6; common to all segments.

Blank arrays default to all ones for backward-compatible constant-rate arrivals. Do not copy a synthetic profile into a real-data scenario.

### `listings_template.csv`

Adds `physical_asset_ids_json`: JSON array of stable physical asset IDs, length exactly `capacity_units`. Use the same ID across multiple Listing rows when they refer to the same actual device.

### `supplier_reliability_template.csv`

Adds `shared_capacity_units`: blank means number of distinct physical assets registered for that owner; otherwise enter a non-negative integer no larger than that count.

The assembler requires exact current headers. Update old analyst CSV files to the 0.10 header before running the new assembler.

## 6. Calibration requirements

Temporal demand multipliers should be derived from time-stamped demand-intent records, including unconverted/lost inquiries where available. The analysis must document:

- timezone and any daylight-saving treatment;
- observation start/end and missing periods;
- whether arrival timestamps represent first customer intent or a later contact/quote event;
- day-of-week and hour-of-day aggregation rules;
- smoothing or shrinkage used for sparse categories/locations;
- normalization method and whether holidays/seasonality are excluded or separately represented.

A flat profile is the correct default when temporal data are insufficient. Do not infer hour-of-day or weekday effects from the synthetic demo.

Physical asset IDs should be reconciled against an approved, de-identified asset registry. A listing identifier is not automatically a physical asset identifier. A device with a listing price/owner/location history may have several Listing IDs over time, but the same active physical unit must not be counted more than once in overlapping availability periods.

Owner shared capacity should come from observed owner inventory/contract terms or explicit analyst assumptions with provenance. It must not be inferred simply by adding Listing capacities if those Listings may expose the same devices.

## 7. CLI and outputs

Assemble a canonical config:

```bash
python -m examples.simulation.assemble_simulation_config \
  --metadata /path/to/simulation_metadata.json \
  --segments /path/to/segment_process.csv \
  --choices /path/to/listing_choices.csv \
  --listings /path/to/listings.csv \
  --suppliers /path/to/supplier_reliability.csv \
  --output /path/to/event_simulation_config.json
```

Run:

```bash
python -m examples.simulation.run_simulation \
  --input /path/to/event_simulation_config.json \
  --output-dir /path/to/simulation-results \
  --replications 500
```

Outputs include `aggregate_metrics.csv`, `per_listing_aggregates.csv`, `per_asset_aggregates.csv`, `temporal_arrival_profiles.csv`, `replications.csv`, and `simulation_report.json`. A captured event log remains restricted to one replication and is embedded in that replication result in `simulation_report.json`. The temporal CSV includes `occurrences_in_horizon`; a zero weekday occurrence count marks an unobserved weekday, not zero demand.

## 8. Limitations

- Arrival intensity is piecewise constant by hour-of-day and weekday; it does not capture event-driven bursts or within-hour clustering.
- All segments share the calendar start weekday, but they may have separate normalized profiles.
- Shared physical assets are constrained across Listings only when stable `physical_asset_ids` are supplied.
- Listing eligibility, asset location changes, transfers between zones and device-specific category substitutions are not modelled.
- Owner shared capacity is a fixed concurrent unit ceiling; accepted-but-not-yet-delivered orders do not reserve a unit until delivery.
- Supplier decisions do not respond strategically to congestion, commission changes or past outcomes.
- Delivery delay remains exogenous; road routing and vehicle capacity are not coupled to this engine.
- Rental duration remains lognormal mean/CV rather than direct survival-process resampling; competing write-off/loss risks are not yet simulated as separate competing events.
- Financial outputs remain management contribution, not cash flow, profit statement or investment NPV.
- This is not a production reservation/inventory authority. No concurrency lock or real asset hold is implemented.
