# MEPO 0.17.0 — Multi-Trip Shared-Fleet Scheduling

## Purpose

MEPO 0.17 extends the 0.16 multi-category integrated operations MILP. The decision for a vehicle and 24-hour period is now a complete ordered vehicle-day schedule, potentially containing multiple depot-to-depot trips, rather than a single route.

A physical asset can be moved at most once per period, regardless of the number of trips. All categories still compete for the same vehicles, route capacity, owner-period transfer capacity and lane-period capacity.

## Sets and variables

- `V`: heterogeneous vehicles.
- `T`: 24-hour planning periods.
- `M`: candidate physical asset × directed lane movements.
- `Q(v,t)`: generated feasible, ordered vehicle-day schedules for vehicle `v` in period `t`.
- `q[v,t,s]`: binary selection of complete schedule `s` for vehicle `v` in period `t`.

The master model selects at most one schedule for each vehicle and period:

\[
\sum_{s\in Q(v,t)} q_{vts}\leq 1 \quad \forall v,t.
\]

Every selected schedule is an ordered sequence of `1..max_trips_per_vehicle_period` trips. Each trip is a separate depot-to-depot VRPTW route. Trips within a schedule cannot share an asset movement, and the same physical asset cannot be moved twice in a period.

## Trip construction and timing

For a first trip, the departure is the vehicle's declared `shift_start_min`. For trip `j+1`:

\[
D_{j+1}=R_j+\tau_v^{depot}+\rho_v^{rest},
\]

where:

- `R_j` is the previous trip's depot return time;
- `depot_turnaround_min` (`\tau`) is the unloading/reloading and vehicle-preparation interval;
- `driver_rest_between_trips_min` (`\rho`) is a separate, sequential driver-rest interval.

The next trip is re-solved with `D_(j+1)` as its actual vehicle shift start. MEPO does not shift an already solved route forward: this could violate asset pickup windows or the driver's shift end. If a trip cannot be solved within the remaining shift, that schedule is not generated.

The last trip must return to the depot no later than `shift_end_min`. Every trip starts and ends at the same common depot. The vehicle is assumed to be at the depot during turnaround and rest; no remote staging or multiple depots are represented.

## Vehicle cost accounting

For a vehicle-day schedule `s`:

\[
C_{vts}=F_v+c_v^{km}\sum_j d_{vtsj}
+c_v^{hour}\frac{R_{last}-S_v}{60},
\]

where `F` is the fixed activation cost charged once for the entire vehicle-day, `d` is each trip's total distance, and the paid span runs from the first shift departure `S` to the final depot return `R_last`.

The paid span includes intervening turnaround and rest intervals. This is a transparent shift-cost assumption, not a universal payroll rule. Analysts must align it with employee/contractor terms and distinguish paid from unpaid breaks if required. Lane non-vehicle transfer cost remains separate to avoid double counting vehicle/driver costs.

## Candidate schedule generation and optimality

For each vehicle, day and remaining asset-lane movement subset, MEPO enumerates eligible trips up to `max_moves_per_route`. Each trip's single-vehicle route is solved by the exact small-instance VRPTW subproblem at its actual departure time. The generator recursively builds ordered schedules up to the declared maximum trip count.

`max_trip_schedule_columns_per_vehicle_period` caps the complete schedule-column universe per vehicle and day. If the cap is exceeded, the scenario is rejected with an error. MEPO never silently truncates the candidate universe and then reports an optimum. The shared wall-clock budget continues to cover schedule generation and the master MILP.

An `optimal` status is scoped to the complete generated ordered schedule universe, movement-option limits and deterministic assumptions. It is not a proof of optimality for an unrestricted real-world routing problem.

## Input contract changes

### Per vehicle (`vehicle_fleet.csv`)

- `depot_turnaround_min`: non-negative number of minutes between return and the next departure for unloading/reloading/preparation.
- `driver_rest_between_trips_min`: non-negative number of minutes added after turnaround and before the next trip.

These intervals are sequential and non-overlapping by design. Both are per vehicle. Do not infer missing values from another vehicle.

### Scenario metadata

- `max_trips_per_vehicle_period`: integer 1–3; default 1 preserves the 0.16 one-route behavior.
- `max_trip_schedule_columns_per_vehicle_period`: integer cap 1–50,000; default 5,000.

The updated fleet CSV header adds the two vehicle timing fields. The assembler still accepts the exact legacy 0.16 fleet header; legacy rows receive `depot_turnaround_min=30` and `driver_rest_between_trips_min=0`. For any multi-trip observed-data run, use the current template and explicitly document the values.

## Output audit fields

- Every route stop carries `trip_number`, `trip_departure_min` and `trip_return_min`.
- Every selected vehicle-day schedule includes `trip_count` and an ordered `trips` array.
- Every physical asset movement carries `trip_number`.
- `simulation_schedule` carries vehicle, period and trip number, alongside asset lock, vehicle departure and service-complete arrival.
- `vehicle_trip_schedules.csv` reports one row per trip.
- `route_loads.csv` remains stop-level and retains the trip number.

## Compatibility

- `max_trips_per_vehicle_period=1` preserves the 0.16 one-trip-per-vehicle-period model and route cost semantics.
- The 0.16 vehicle fleet CSV header remains accepted. Current templates include the new columns.
- The existing multi-category, asset-identity, vehicle-category compatibility, normalized-load, kg, m3, lane, owner, inventory and capital constraints are retained.

## Limitations

- Fixed 24-hour periods, maximum seven periods, and one common depot.
- At most one complete daily schedule per vehicle and period; each schedule contains at most three trips.
- Turnaround and rest are deterministic and sequential; no continuous-driving limits, duty-cycle rules, split shifts, driver assignment, or legal-regulation engine.
- No mid-trip reload, intermediate depot, multiple depots, time-dependent traffic, stochastic travel, stochastic breakdown, vehicle maintenance calendar, or live dispatch.
- The route and schedule candidate universe is deliberately bounded by movement options, moves per trip, and schedule-column cap. Only one cost-minimal single-trip route is retained per movement subset and departure; alternative time/cost Pareto patterns are omitted.
- `vehicle_load_units`, kg and m3 remain additive capacity checks, not three-dimensional packing or medical-handling compatibility.
- All demonstration data and costs are synthetic. Passing tests validate software contracts and model mechanics, not real fleet feasibility or business economics.
