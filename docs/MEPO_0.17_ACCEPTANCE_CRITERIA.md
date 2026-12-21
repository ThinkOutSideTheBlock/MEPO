# MEPO 0.17 — Acceptance Criteria

## Multi-trip generation

- [ ] A vehicle-period decision is one complete ordered daily schedule, not several independent MILP activations.
- [ ] A schedule can contain 1..`max_trips_per_vehicle_period` trips.
- [ ] Every trip starts and ends at the common depot.
- [ ] Each trip is solved at its actual departure time; previously solved stops are not blindly shifted.
- [ ] A later trip departure is no earlier than prior return + vehicle depot turnaround + driver rest.
- [ ] Every trip returns no later than the vehicle shift end.
- [ ] Pickup availability lower bounds and exclusive upper bounds are respected on later trips.
- [ ] No physical asset movement appears twice in one daily schedule.
- [ ] Existing inventory, asset occupancy, owner-period and lane-period limits apply across all trips.
- [ ] Categories continue to share the same vehicle and payload capacities.

## Cost accounting

- [ ] Vehicle activation cost is charged once per vehicle-day, not once per trip.
- [ ] Distance cost equals the sum of distances across every selected trip.
- [ ] Driver cost uses the paid span from first departure/shift start to final depot return, including declared turnaround and rest.
- [ ] Non-vehicle lane cost remains separate from vehicle/driver cost.
- [ ] Extracted total objective reconciles to the master MILP objective.

## Schedule-column completeness and optimality

- [ ] Every generated trip subproblem is certified optimal or the run aborts; a partial trip universe is not silently used.
- [ ] `max_trip_schedule_columns_per_vehicle_period` caps the complete ordered schedule universe per vehicle-day.
- [ ] A schedule-column cap breach rejects the instance instead of reporting an optimum over a truncated universe.
- [ ] The shared wall-clock budget covers all trip generation plus the master MILP.
- [ ] Optimality metadata names the complete generated ordered schedule universe and bounded assumptions.
- [ ] Documentation discloses that one cost-minimal trip route is retained per movement subset/departure; alternative Pareto route-time patterns are not retained.

## Output and compatibility

- [ ] Route stops include `trip_number`, `trip_departure_min` and `trip_return_min`.
- [ ] Route selections include `trip_count` and ordered trip summaries.
- [ ] Asset moves and simulator schedules preserve `vehicle_id`, `period` and `trip_number`.
- [ ] `vehicle_trip_schedules.csv` has one row per selected trip.
- [ ] `route_loads.csv` retains trip number and payload audit values.
- [ ] `max_trips_per_vehicle_period=1` preserves the 0.16 one-route behavior.
- [ ] Legacy 0.16 fleet CSV headers remain accepted with documented defaults.
- [ ] Updated fleet CSV headers and scenario metadata round-trip through the strict assembler.
- [ ] JSON Schemas validate the new route/trip outputs.
- [ ] All prior multi-category, physical asset, weight/volume, owner/lane, purchase and demand conservation tests pass.

## Honest scope

- [ ] Fixed 24-hour periods and at most seven periods.
- [ ] One common depot; no intermediate depot or mid-trip reload.
- [ ] Deterministic static travel; no time-dependent congestion or stochastic travel.
- [ ] No continuous-driving break calendar, legal compliance engine, driver assignment, vehicle maintenance or live dispatch.
- [ ] Synthetic examples are clearly marked and not represented as observed operating evidence.
