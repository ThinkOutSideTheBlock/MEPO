# MEPO 0.12.0 — Test and Verification Record

## Full test suite

- Command: `python -m pytest -q`
- Result: **301 passed**
- Runtime: **22.11 seconds**
- Skips / deselections: none reported in the full-suite output.

The suite covers:

- event-simulation scheduled transfers and physical-asset location state;
- one device shared across multiple zone-specific Listings;
- no availability during transit, arrival unlock, occupied-at-departure failure, lane capacity and non-overlapping schedules;
- platform/owner transfer cost attribution and ownership validation;
- historical asset-transfer contract, timestamps and CSV round-trip;
- descriptive transfer-lane calibration by equipment category and directed OD pair, including sample-size warnings, duplicate-ID rejection and source hashing;
- aggregate single-category geographic rebalancing MILP, inventory conservation, travel-period semantics and lane capacity;
- independent brute-force oracle for a small MILP instance;
- schema export and CLI compatibility.

## Demonstration executions

- `outputs/0.12/geographic_rebalancing/`: three-zone, seven-period aggregate MILP; solver status `optimal`; objective 14,892,000 Toman; 1 lane-period movement decision (2 units on A→B); 14 aggregate unmet units.
- `outputs/0.12/event_simulation/`: two-zone one-asset transfer, 20 replications; mean deliveries 2.70; mean platform contribution 830,280 Toman.
- `outputs/0.12/event_simulation_trace/`: one-replication event-log run; 1 transfer started and completed; mean deliveries 2.00.
- `outputs/0.12/transfer_lane_calibration/`: 8 synthetic historical transfer events summarized into 2 category × OD groups; 2 low-sample warnings are expected for the single-observation hospital-bed group.

These outputs use fully synthetic inputs. They are software-validation fixtures, not observed demand, logistics costs, travel times or operating recommendations.

## Schema validation

JSON Schema validation passed for:

- the geographic rebalancing scenario input;
- the geographic rebalancing plan output;
- the two-zone transfer simulation config;
- the 20-replication simulation report;
- the one-replication event-log simulation report.

The repository currently contains 34 CSV templates, 5 JSON templates and 68 JSON Schemas (35 estimation, 14 simulation, 7 rebalancing, 8 sourcing, 2 portfolio and 2 inventory).

## Interpretation limits

The aggregate optimizer operates on interchangeable units of one declared equipment category, whereas the event simulator moves explicit physical asset IDs. No automatic adapter currently maps the aggregate solution to individual asset IDs. Vehicle routing, driver scheduling, road congestion, transfer failure probability and uncertain travel times are not modeled.
