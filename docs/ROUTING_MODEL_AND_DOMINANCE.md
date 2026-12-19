# MEPO 0.1-G — Routing Model, Load Flow and DP Dominance

## 1. Exact scope of the implemented routing problem

The current implementation is a deterministic single-day, single-common-depot VRPTW for a homogeneous fleet. It has:

- fixed task service durations;
- deterministic static Euclidean travel times;
- hard service-start time windows;
- pickup-before-delivery precedence for each same-day pair;
- same-vehicle enforcement for each pair;
- signed vehicle load flow at every stop;
- route start and end at the common depot;
- route cost consisting of fixed vehicle activation, total distance, and paid shift time from shift start to depot return.

It does not support mid-route depot reload, multi-depot routing, vehicle breaks, heterogeneous vehicles, time-dependent travel, stochastic travel, time-dependent driver costs, or multi-day joint routing.

## 2. Signed load-flow convention

Each task stores:

- `load_units`: positive magnitude of physical load handled by the task;
- `load_delta`: signed change in the vehicle's current load.

| Task type | `load_delta` |
|---|---:|
| `supplier_pickup` | `+load_units` |
| `customer_pickup` | `+load_units` |
| `customer_delivery` | `-load_units` |
| `supplier_return` | `-load_units` |

For the ordered stops on vehicle `v`:

\[
L_{v,0}=0,\qquad L_{v,k}=L_{v,k-1}+q_{t_k},
\]

\[
0\le L_{v,k}\le Q_v,\qquad L_{v,n}=0.
\]

The previous `conservative_total_route_load` rule (sum of all positive pickup load across the entire route) has been retired. It could overstate the actual maximum simultaneous load because delivered assets are unloaded before later pickups.

`vehicle_load_units` on the asset record is the canonical vehicle-capacity demand. An explicit rental-level `route_load_units` override may be used for a special handling case. `capacity_units` remains in the sample asset file as a legacy compatibility field; it is not the preferred new input.

## 3. DP state and dominance rule

The DP state is:

\[
(mask,last),
\]

where `mask` identifies visited tasks and `last` identifies the current node.

For a fixed state:

- current node is identical;
- current visited-task set is identical;
- current net load is the sum of the fixed signed deltas in `mask`;
- pickup/delivery pair state is derivable from `mask` because every pair has exactly one pickup and one delivery.

A label stores distance from depot through the last task, departure time from the last task after service, route path, service-start times and load diagnostics.

At the same `(mask,last)`, label A dominates label B when:

\[
Distance_A\le Distance_B\quad\text{and}\quad Depart_A\le Depart_B,
\]

with at least one strict inequality for strict dominance.

### Why this dominance is valid under the 0.1-F assumptions

Consider any feasible continuation from label B. Both labels are at the same node with the same visited set, pair state and net load. Because A departs no later, A can wait at the current node until B's departure time and then follow the exact same continuation. Static travel times and fixed service durations preserve the downstream arrival/service schedule. The continuation has the same incremental distance and same final return time; A has no greater prefix distance. With non-negative distance and paid-shift cost coefficients, A's resulting route is no more expensive and remains feasible. Therefore B can be discarded for that state.

This argument relies on all of the following:

1. Deterministic, static travel times (not time-dependent congestion).
2. Waiting is permitted at the current node and does not consume a separate scarce resource or violate a waiting restriction. Waiting is included in paid elapsed shift time; A can wait to reproduce B's downstream schedule, so final paid-shift time is no greater.
3. Driver cost is linear in total elapsed time from shift start to depot return; no peak-hour premium or nonlinear overtime tier.
4. Service duration at each task is fixed and independent of arrival time, current load, or route history.
5. Future costs do not depend on omitted path history (no route-history tolls, fatigue state or driver-specific cumulative restrictions).
6. Every pair contains exactly one fixed pickup and one fixed delivery; pair state is derivable from the visited mask.
7. Each task's load delta is fixed and additive; current net load is derivable from the visited mask.
8. Capacity is enforced as hard stop-level load flow, not as a soft penalty.
9. The vehicle starts and ends at the same depot, and there is no mid-route depot reload.

If a future version introduces time-dependent travel/cost, driver breaks, load-dependent service, mid-route reload, soft capacity, resource-constrained waiting or any route-history-dependent cost, the dominance proof must be revisited and the DP state may need to be expanded.

## 4. What the MILP optimality status means

The set-partitioning MILP chooses a least-cost subset of the route columns supplied by the DP, subject to each task being covered exactly once and the number of selected routes not exceeding the fleet size.

A solver status of `optimal` and a zero MILP gap prove optimality only over those generated route columns and the stated simplified formulation. They do not alone prove that the DP enumerated every physically feasible route for arbitrary instances.

The output therefore reports:

`optimality_scope = set_partitioning_over_dp_generated_route_columns`

and includes route-column count, DP state count and DP label count. The optional `audit_route_columns=True` mode exposes the generated columns for test instances of at most 10 tasks; it is intended for audit/oracle use, not routine large output.

## 5. Independent exhaustive-oracle tests

`tests/test_route_exhaustive_oracle.py` independently enumerates every pair-complete task subset, all task permutations for each subset, all feasible route columns under the physical load/time/shift constraints, and all set partitions using the available vehicles.

Eight parameterized instances compare the production DP + MILP objective with the independent exhaustive objective. In audit mode, each case also compares the full set of DP-generated route columns (task subsets and minimum route costs) against independently enumerated feasible columns, not only the final fleet objective. The instances vary:

- number of pickup-delivery pairs;
- binding vehicle capacity;
- tight service windows;
- waiting-dominant earliest times;
- service duration and coordinate spread.

The current test suite contains 8 oracle cases and all pass. The test suite asserts equality of feasible route-column sets and minimum cost per column for each instance, in addition to equality of the fleet set-partitioning objective. This is meaningful bounded-instance evidence, not a mathematical theorem for all route sizes. Forced mid-route depot-return/reload cases are explicitly out of scope and are not claimed as validated.

## 6. Counterexample fixed by signed load flow

A single vehicle with capacity 1 can serve four separate one-unit jobs sequentially:

`pickup A (+1) → deliver A (-1) → pickup B (+1) → deliver B (-1) → ...`

The sum of positive pickup deltas is 4, but maximum simultaneous physical load is 1. A total-positive-load rule would reject this valid route; signed stop-level load flow correctly accepts it.
