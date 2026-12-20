# MEPO 0.11.0 — Empirical Simulation Calibration

## Purpose and boundary

MEPO 0.11 connects two existing empirical estimators to the event-driven simulator:

1. request timestamps plus explicit hourly observation coverage estimate segment-level hourly and weekday arrival multipliers;
2. grouped Kaplan–Meier return-duration curves calibrate Listing-level rental duration in the simulator.

It also adds category, static service-zone and IANA-timezone anchors to simulation segments. These are calibration keys and fixed geographic eligibility labels. **Cross-zone asset transfers, travel time and rebalancing are not simulated in 0.11.**

The simulator remains an analytical research kernel, not a production booking, inventory, dispatch or payment system. Synthetic calibration fixtures are software tests only.

## 1. Exposure-aware temporal arrival calibration

### Input grain

`temporal_hourly_coverage_template.csv` has one row per:

`equipment_category × location_id × local_date × hour_of_day`.

Fields:

- `observed_hours`: known source exposure in that local-clock hour, between 0 and 2. Use 0 for a known source outage/unobserved hour. During a daylight-saving fall-back, two actual hours may map to the same local hour and be represented as 2.0. Partial coverage is allowed.
- `timezone_name`: IANA zone, e.g. `Asia/Tehran` or `Europe/Berlin`.
- The local date and hour are interpreted in that IANA zone.

Emit a coverage row for every relevant date/hour, including zero-request cells. Do not omit a known outage row and then allow the model to treat the gap as a full zero-demand hour. Every hour-of-day and weekday must have positive aggregate exposure, and the bipartite weekday-hour exposure graph must be connected, for the main effects to be jointly identifiable.

`demand_requests_template.csv` is reused. Include all distinct rental-intent requests, including lost requests, rather than only completed rentals. The estimator converts each timezone-aware `request_received_at` timestamp into the IANA zone for the matching category/location group. A request falling in an unobserved temporal cell is rejected.

### Model

For weekday \(d\) and local hour \(h\):

\[
E[N_{d,h}] = E_{d,h}\,\mu\,\beta_d\,\alpha_h,
\]

where `E[d,h]` is observed exposure in hours; \(\mu\) is the baseline arrival intensity per hour; \(\alpha_h\) and \(\beta_d\) are mean-one hourly and weekday multipliers. The output baseline daily rate is \(24\mu\).

An alternating penalized Poisson/IPF fit estimates the main effects. The default neutral prior adds 24 exposure-hours per main-effect cell, shrinking sparse estimates toward a flat profile. The estimator reports exposure, counts, convergence, iteration count and the maximum parameter change. A non-converged profile is provisional; applying it is rejected by default and requires the explicit `--allow-nonconverged-temporal` CLI flag. Zero-request groups are a separate case: they retain a zero baseline for that covered window, but their neutral shape multipliers are explicitly unestimated and warnings are carried into the calibrated config provenance note. If a fully observed group has zero requests, it returns a zero baseline with neutral placeholder multipliers and explicitly marks the temporal shape as unestimated.

Limitations:

- The model has hour and weekday main effects only; no hour-by-weekday interaction.
- It does not model seasonality, holidays, weather, event effects, autocorrelation or burst clustering.
- The prior is a smoothing assumption, not observed demand.
- The fitted profile is descriptive, not causal.
- The simulation clock remains fixed at 24 hours/day. Although historical timestamps are bucketed using IANA timezones, daylight-saving transitions are not simulated internally. Do not apply a profile to a DST-transition horizon without a documented fixed-clock policy or a future DST-aware engine.

## 2. Kaplan–Meier rental duration in the simulator

The existing 0.4 `RentalDurationRecord` and `kaplan_meier()` estimator are reused. Episodes with actual return are events; active episodes are right-censored at `observed_through_at`. Lost, written-off and other terminal competing events are retained in the source dataset but excluded from the simple return KM curve and counted in the calibration bundle warning.

Profiles are grouped by equipment category, location and ownership channel. Each Listing can receive its own `rental_duration_km_curve`; an uncalibrated Listing continues to use the segment-level lognormal fallback.

The simulator draws from the discrete event mass implied by adjacent survival values:

\[
p(T=t_k)=S(t_{k-1})-S(t_k).
\]

The final survival value is unresolved tail mass, not a probability that can be assigned a known return date. **MEPO does not extrapolate it.** A draw in that residual mass keeps the device and any owner-capacity slot occupied through the rest of the finite simulation horizon and increments `rental_duration_tail_unresolved`.

Because actual observed rental episode durations already include extensions, a segment with any empirical KM Listing must set `extension_probability=0`. This prevents double counting extensions. If the calibration group has no observed return events, no KM profile is emitted; the parametric fallback remains and a warning is recorded.

The KM profile is still subject to the non-informative censoring assumption. It is not a competing-risks estimator, does not account for informative censoring, and only describes return times within observed support.

## 3. Static service-zone anchors

A simulation segment may now specify `equipment_category`, `service_zone_id` and `timezone_name`. Category and service zone must be specified together. The calibration bundle matches temporal profiles by category/zone and duration profiles by category/zone/channel. The global optional `simulation_start_date` must agree with the weekday anchor.

These fields do not create transfer arcs. A physical asset remains in its one service segment/zone under the current identity contract. Cross-zone movement requires observed transfer events, a travel-time/cost matrix and explicit transfer resource constraints; these are deferred rather than approximated.

## 4. Build a calibration bundle

The new CLI consumes existing P0 request and rental episode CSVs plus the new hourly coverage CSV:

```bash
python -m examples.simulation.calibrate_from_history \
  --requests /path/to/demand_requests.csv \
  --temporal-coverage /path/to/temporal_hourly_coverage.csv \
  --rentals /path/to/rental_episodes.csv \
  --data-provenance observed \
  --provenance-note "De-identified source extracts; window, timezone and missingness documented" \
  --prior-exposure-hours 24 \
  --output-bundle /path/to/simulation_calibration_bundle.json
```

To apply it to a prepared simulation config in the same step:

```bash
python -m examples.simulation.calibrate_from_history \
  --requests /path/to/demand_requests.csv \
  --temporal-coverage /path/to/temporal_hourly_coverage.csv \
  --rentals /path/to/rental_episodes.csv \
  --data-provenance observed \
  --provenance-note "Documented provenance statement" \
  --output-bundle /path/to/simulation_calibration_bundle.json \
  --config-input /path/to/event_simulation_config.json \
  --config-output /path/to/event_simulation_config_calibrated.json \
  --require-duration-profiles
```

`--require-duration-profiles` fails if a selected Listing has no empirical KM group. Omit it only when the analyst explicitly accepts the segment lognormal fallback for missing groups. A non-converged temporal profile is rejected by default; `--allow-nonconverged-temporal` is an explicit opt-in and the acceptance is recorded in the calibrated configuration provenance note. The config must identify every segment by `equipment_category` and `service_zone_id`; the temporal bundle's timezone is attached as provenance. The config's `data_provenance` becomes `mixed` when synthetic and observed inputs are combined.

## 5. Data and privacy

Reuse the existing de-identified P0 `demand_requests` and `rental_episodes` exports. Add `temporal_hourly_coverage` as an analyst-prepared coverage table, not a daily operations form. Retain the raw source extract in the secure business repository. Do not put customer names, phone numbers, exact home addresses, health/clinical data, owner personal identifiers or account information into MEPO.

The calibration operator must document:

- the timestamp meaning (first distinct intent, not repeated follow-up contacts);
- IANA timezone and daylight-saving policy;
- observation dates and partial/missing hourly periods;
- prior exposure hours and estimator convergence;
- return-vs-censoring definitions and excluded competing events;
- whether each segment zone is a fixed service zone and whether inter-zone transfers are omitted.

## 6. Reproducibility and acceptance

The CLI-generated bundle also records SHA-256 content fingerprints and row counts for the three source tables (`demand_requests`, `temporal_hourly_coverage`, `rental_episodes`); source paths and original filenames are not persisted. The bundle records data provenance, temporal coverage/count diagnostics, duration group counts, KM support and limitations. The simulation input hash changes when the calibration bundle is applied. JSON Schemas are exported for the temporal input/estimate, simulation calibration bundle, duration survival point and updated simulation config.

The 0.11 acceptance tests cover timezone conversion, exposure gaps, zero-demand groups, DST repeated-hour exposure, normalization, grouped KM conversion, residual-tail behavior, extension double-count prevention, calibration application, static zone anchors, CSV round-trip and schema validation. Passing these tests validates software behavior, not the empirical validity of a future real-data calibration.
