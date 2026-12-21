# MEPO 0.15.0 — Heterogeneous Fleet in Integrated Operations

## Purpose

MEPO 0.15 extends the 0.14 integrated multi-period purchase, service, asset-location and vehicle-routing MILP to a heterogeneous vehicle fleet. Vehicles may differ in capacity, shift start/end, fixed activation cost, per-kilometre cost and driver hourly cost.

## Formulation change

A route column is now indexed by `(period, vehicle_id, movement_subset)`, rather than only `(period, movement_subset)`. The route-generation stage solves each candidate movement subset against each vehicle's own capacity, shift and cost parameters. The master MILP selects among those vehicle-specific columns.

For each vehicle `v` and period `t`:

\[
\sum_{k\in R_{vt}} r_k \leq 1
\]

Each column contains one specific vehicle, so vehicle capacity and shift feasibility are enforced by the single-vehicle VRPTW subproblem that generated it. Different vehicles can be selected in the same period, subject to the one-route-per-vehicle-period rule.

## Preserved invariants

- Every paired pickup/delivery task remains on the same vehicle.
- Each selected physical asset movement appears at most once per period.
- Asset location flow, rental occupancy, owner transfer capacity and lane capacity remain in the integrated master MILP.
- Route generation and the master MILP share one wall-clock time budget.
- An incomplete route-column universe is not labelled globally optimal.
- Vehicle and lane costs remain separately reported to avoid silent double counting.

## Current boundaries

- One equipment category per solve; no cross-category shared fleet capacity yet.
- One common depot and static deterministic travel times.
- At most one route per vehicle per 24-hour planning period.
- No mid-shift reload, multiple trips per shift, breaks, driver rules, congestion or stochastic travel.
- Route columns remain bounded by the configured movement-option and per-route limits and the underlying VRPTW task cap.
- Optimality is over the complete generated vehicle-specific route-column universe and declared deterministic assumptions.

## Data implications

The existing `vehicles` array already carries vehicle ID, capacity, shift, fixed activation, per-km and driver-hour costs. No new vehicle table is required for this release. Ensure each vehicle row reflects an actual vehicle or a documented scenario assumption; do not clone a generic vehicle row to represent unknown fleet composition.

## Research interpretation

This is a planning model, not a live dispatch system. Synthetic tests establish implementation behavior only. Fleet composition, vehicle costs, usable load capacity, shift calendars and road travel matrices must be calibrated from documented operational evidence before using the model for business decisions.
