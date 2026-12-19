# MEPO 0.1-G Synthetic Data Dictionary

All rows in `data/synthetic/` are invented test fixtures. Amounts are in Toman; locations are synthetic Cartesian coordinates in kilometres relative to `DEPOT`; timestamps are local naive ISO-8601 strings for test purposes only.

| File | Primary key | Important fields | Purpose |
|---|---|---|---|
| `owners.csv` | `owner_id` | `owner_type`, `verification_status`, `home_location_id`, `active` | Platform and independent owners |
| `assets.csv` | `asset_id` | `owner_id`, `ownership_type`, `equipment_type`, `location_id`, `verification_status`, `operational_status`, `capability_tags`, `vehicle_load_units`, `prep_buffer_hours`, `pre_start_buffer_hours`, `owner_daily_price_toman` | Physical assets and listing attributes |
| `locations.csv` | `location_id` | `x_km`, `y_km`, `region` | Synthetic asset, depot and customer coordinates |
| `existing_bookings.csv` | `booking_id` | `asset_id`, `start`, `end`, `status` | Bookings that already block asset availability |
| `availability_blocks.csv` | `block_id` | `asset_id`, `start`, `end`, `reason`, `active` | Maintenance, owner blackout or other non-rentable intervals |
| `booking_requests.csv` | `booking_request_id` | `selected_asset_id`, `requested_start`, `requested_end`, `required_capability`, `customer_location_id`, delivery window | Customer requests against one selected listing |
| `confirmed_rentals.csv` | `booking_id` | `asset_id`, customer location, rental start/end, confirmation status, delivery/return windows, optional `route_load_units` | Legacy confirmed-rental fixture retained for routing regression tests |
| `vehicles.csv` | `vehicle_id` | `capacity_units`, shifts, fixed, distance and driver costs | Identical synthetic fleet for VRPTW tests |
| `logistics_tasks.csv` | `task_id` | `task_type`, coordinates, service time, time window, `load_units`, `load_delta`, `pair_id`, `pair_role` | Generated task snapshot for the configured planning date |

## Important interpretation rules

- `ownership_type=third_party`: `owner_daily_price_toman` is owner-set, is an input to the platform, and must not be modified by pricing logic.
- `ownership_type=owned`: owner daily price is blank; `config/scenario.json` supplies the platform rate card.
- `capability_tags` is a semicolon-separated list. `required_capability` must match a verified tag in the current prototype.
- `vehicle_load_units` is the canonical, dimensionless normalized vehicle-capacity demand of an asset. It is **not kg or litres**. `capacity_units` remains a legacy compatibility field; task generation uses rental-level `route_load_units` when explicitly supplied, otherwise `vehicle_load_units`, with `capacity_units` as a legacy fallback.
- The resolved load magnitude is fixed at task-generation time. `load_units` on a logistics task is positive; `load_delta` is signed: pickups are positive and deliveries/returns are negative. A route task must have finite `load_units > 0` and `abs(load_delta) == load_units`.
- `prep_buffer_hours` is the post-rental preparation buffer. `pre_start_buffer_hours` is a separate pre-start buffer. The synthetic default pre-start buffer is 0 hours; this is a visible business-policy assumption. Provisional calendar states require an expiry timestamp and a supplied evaluation time; an expired hold does not block availability.
- Asset occupancy intervals are half-open: `[requested_start - pre_start_buffer, requested_end + post_rental_buffer)`. Endpoint touching is not an overlap.
- `pair_id` and `pair_role` link two same-day route tasks. Each pair has one pickup and one delivery; both tasks use the same route, pickup first. Delivery-day and return-day pairs have distinct IDs.
- Every rental record passed to task generation must contain an explicit status. Only `status=confirmed` generates tasks; missing status is a validation error. The booking state-machine example is stored under `examples/` and is not part of the analytical core.
- Blank CSV strings are missing values, not zero. Financial calculation costs and fee amounts must be explicit; use numeric zero only when zero is a deliberate assumption.

## Synthetic-only warning

All prices, commission rates, payment fee rates, costs, coordinates, travel speeds, capacity values and timings are invented for software testing. They are not market recommendations, medical-device operating standards or accounting advice.
