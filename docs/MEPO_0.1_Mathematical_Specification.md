# HISTORICAL — MEPO 0.1-F Mathematical & Business Specification

**Historical label:** Medical Equipment Platform Optimizer (superseded; current project name is Medical Equipment Marketplace Optimization Framework)  
**Version:** 0.1-F (Correctness and End-to-End Closure)  
**Status:** Historical 0.1-F specification retained for audit traceability. It is not the active scope or governance source for 0.1-G.  
**Business configuration:** percentage commission; listing-based customer selection; platform-controlled logistics; flexible pricing for platform-owned equipment.

> **Historical-document notice:** This document records the earlier 0.1-F prototype design. It is retained as an audit artifact, not as an implementation mandate. The authoritative project mission, non-goals, numerical policy, model-development protocol and roadmap are in `docs/MEPO_GOVERNANCE.md`. MEPO is a research/optimization framework, not a marketplace product. The booking workflow described here is illustrative scenario logic only.

---

## 1. Problem definition

MEPO is a decision-support and optimization framework for a medical-equipment rental marketplace with two distinct supply types:

1. **Third-party supply (3P):** an independent owner lists a physical asset and sets its own asking price. The platform does not set or optimize this price. The platform earns an agreed percentage commission on the contractually defined equipment-rental base.
2. **Platform-owned supply (1P):** the platform owns the asset and sets its own rental price through a configurable rate card.

The booking model is **listing-based**. A customer selects a specific listing/asset. MEPO evaluates that exact selected asset; it must not silently substitute another asset. The platform controls the logistics plan and customer-facing fulfillment coordination. The vehicles used for delivery and collection may be owned or contracted; platform control does not imply platform ownership of every vehicle.

The business problem is to make the selected booking feasible, fulfill confirmed bookings reliably, reduce logistics cost, calculate order-level management contribution consistently, and produce traceable operational data that can support later inventory, pricing, finance, and marketplace-economics optimization.

### 1.1 Fixed business decisions

| Decision | MEPO 0.1-F rule |
|---|---|
| Third-party asking price | Set by the independent owner; exogenous input to platform optimization |
| Third-party platform revenue | Percentage commission on the configured equipment-rental commission base |
| Owned-asset asking price | Set by platform through a flexible, versionable rate card |
| Booking | Listing-based; customer-selected asset is immutable during feasibility and booking workflow |
| Logistics | Planned and controlled by platform; vehicle fleet can include contracted capacity |
| Booking confirmation | Third-party owner confirmation required by current synthetic config; platform-owned assets are instant-bookable by current synthetic config |
| Task generation | Only a confirmed booking may generate logistics tasks |

### 1.2 Explicit business-policy parameters

The following are configuration choices, not universal facts:

- Whether a third-party listing may become instant-bookable after separate owner authorization.
- Whether delivery is charged separately, bundled, subsidized, or collected as a pass-through.
- Whether delivery is charged per leg, per booking, by distance, or by zone.
- Refund, cancellation, no-show, late-return, damage, dispute, tax, and chargeback rules.
- Pre-start buffer and post-rental preparation buffer by asset/category.
- Driver pay basis (current model assumes driver cost accrues from shift start until return to depot).
- Vehicle sourcing (owned vs contracted).

MEPO must echo active financial and operational policies in every output. It must not silently substitute null parameters with real-world assumptions.

---

## 2. Scope and non-goals of 0.1-F

### Included

- Third-party and platform-owned asset records.
- Owner-set third-party pricing and percentage commission calculation.
- Platform-owned marginal-tier rate card, with fail-fast monotonicity validation.
- Booking eligibility and half-open interval conflict checks.
- Temporary holds and explicit in-memory booking state transitions.
- Booking-to-confirmed-rental conversion and automatic daily task generation.
- Signed vehicle load changes and stop-level capacity feasibility.
- Deterministic single-day, single-depot, homogeneous-fleet VRPTW for small instances.
- Set-partitioning MILP over DP-generated route columns.
- Order-level management contribution with explicit financial-treatment metadata.
- Synthetic examples, regression tests, and an eight-case exhaustive small-instance routing oracle.

### Explicitly not included

- Production-grade transactional booking locks, payment capture, settlement, payout, refunds, invoices, tax, chargebacks, or dispute handling.
- Multi-day joint routing across a rental period.
- A single driver/vehicle remaining assigned to an asset for the whole rental duration.
- Mid-route depot reload / vehicle replenishment.
- Heterogeneous fleets, vehicle-specific skills, driver breaks, shifts with multiple depots, road-network traffic, stochastic travel, time-dependent congestion costs, or dynamic insertion into live routes.
- Calibrated demand forecasting, supplier behavior, customer price elasticity, Stackelberg equilibrium, auction design, or reinforcement learning.
- A valid owned-vs-third-party investment comparison or owned-asset NPV/ROI until lifecycle cost inputs are supplied.

---

## 3. Sets and indices

| Symbol | Definition |
|---|---|
| `A` | Physical equipment assets |
| `A^O` | Platform-owned assets |
| `A^S` | Third-party assets |
| `J` | Booking requests / bookings |
| `K` | Owners, including platform as one owner |
| `C` | Equipment categories |
| `G` | Geographic service regions |
| `V` | Platform-controlled vehicles / driver shifts |
| `N` | Confirmed logistics service tasks for one planning date |
| `L` | Locations: depot, owner sites, customer sites |
| `T` | Time values in minutes from planning-day origin |

Ownership partition:

\[
A=A^O\cup A^S,\qquad A^O\cap A^S=\emptyset.
\]

Each asset has exactly one registered owner. A listing is a commercial offer attached to a physical asset; listing and asset are distinct entities.

For request `j`, `a(j)` is the exact asset selected by the customer. In 0.1-F, `a(j)` is an input, never a platform decision variable.

---

## 4. Input parameters

### 4.1 Booking and asset parameters

| Parameter | Meaning |
|---|---|
| `s_j`, `e_j` | Requested rental start and end |
| `wD_j = [wD_j-, wD_j+]` | Customer's delivery arrival window |
| `wP_j = [wP_j-, wP_j+]` | Collection window, if supplied |
| `q_j` | Required technical capability/specification set |
| `tags_a` | Verified capability tags for asset `a` |
| `state_a` | Operational state of asset `a` |
| `verification_a` | Asset verification state |
| `owner_verification_k` | Owner verification and active state |
| `pre_a` | Pre-start buffer in hours for asset `a` |
| `post_a` | Post-rental processing buffer in hours for asset `a` |
| `loc_a` | Current/registered pickup location for asset `a` |
| `loc_j` | Customer location |
| `r_a` | Vehicle load/space demand of asset `a` |

`pre_a` and `post_a` are separate parameters. In the current synthetic config, `pre_a = 0` by default; `post_a` is taken from each asset's `prep_buffer_hours` field. The zero pre-start buffer is an explicit business-policy assumption, not a mathematically necessary rule.

### 4.2 Pricing and financial parameters

| Parameter | Meaning |
|---|---|
| `p^S_a` | Third-party owner asking price per rental unit; exogenous and immutable to platform pricing |
| `p^O_{c,g,d}` | Platform-owned rate-card total for category `c`, region `g`, duration `d` |
| `tau_c` | Percentage commission rate for category `c` |
| `D_j` | Delivery fee collected from customer, if applicable |
| `C^D_j` | Actual delivery/collection cost borne by platform |
| `C^pay_j` | Payment processing cost |
| `C^sup_j` | Customer support / transaction servicing cost |
| `C^maint_j` | Explicit maintenance cost allocated to owned asset use |
| `C^cap_j` | Illustrative capital cost allocation; not a lifecycle valuation unless all required inputs exist |
| `Dep_j` | Refundable deposit; liability excluded from GMV, revenue and commission base |

### 4.3 Logistics parameters

| Parameter | Meaning |
|---|---|
| `d_uw` | Distance from location `u` to `w` |
| `t_uw` | Deterministic travel time from `u` to `w` |
| `Q_v` | Vehicle capacity in declared vehicle-load units |
| `H_v` | Driver shift window |
| `s_n` | Service duration at task `n` |
| `[e_n,l_n]` | Task service-start window |
| `load_units_n` | Positive magnitude of asset load handled by task `n` |
| `load_delta_n` | Signed vehicle-load change at task `n`: positive for pickups, negative for deliveries/returns |
| `c^km_v` | Variable vehicle cost per kilometre |
| `c^hr_v` | Driver cost per paid shift hour |
| `F^veh_v` | Vehicle activation cost |

### 4.4 Risk parameters

Cancellation, rental extension, return delay, equipment failure, unverified availability and supplier non-response are scenario inputs only in 0.1-F. They are not calibrated probabilities until adequate real observations are available.

---

## 5. Price formation

### 5.1 Third-party quote

The independent owner controls the third-party asking price:

\[
B_j^{3P}=p^S_{a(j)}\times d_j.
\]

The platform reads this price and calculates commission. The pricing module must not mutate the asset record or overwrite the owner's price. Any market reference shown to an owner is advisory only and must not silently alter the listing price.

### 5.2 Commission

Current synthetic policy:

\[
Commission_j=\tau_{c(j)}\times B_j^{3P}.
\]

Current synthetic config uses 15% for each of the three benchmark categories. This is a test input, not a recommended commercial rate.

`commission_base_treatment = gross_equipment_rental`. The current synthetic policy makes no discount, tax, refund or chargeback adjustments; these assumptions are explicitly echoed in financial output. A production contract must define those rules before live settlement.

### 5.3 Platform-owned marginal-tier rate card

Owned pricing uses marginal-tier pricing. Let `m_c(k)` denote the marginal price for rental day `k` in category `c`, including the region multiplier:

\[
P_{c,g}(d)=\sum_{k=1}^{d}m_{c,g}(k).
\]

The marginal day rate is determined by the duration band of that day:

- Day 1–3: base daily rate × region factor × multiplier `1-3`.
- Day 4–7: base daily rate × region factor × multiplier `4-7`.
- Day 8–14: base daily rate × region factor × multiplier `8-14`.
- Day 15 onward: base daily rate × region factor × multiplier `15+`.

Config validation checks, for all configured categories and regions and all integer durations from day 1 through day 60 (or the configured maximum):

\[
P_{c,g}(d+1)\geq P_{c,g}(d),
\]

\[
\frac{P_{c,g}(d)}{d}\geq\frac{P_{c,g}(d+1)}{d+1},
\]

and marginal multipliers are non-negative and non-increasing across duration bands. Invalid rate-card configuration fails fast.

The marginal-tier method prevents the previous defect where a longer rental could have a lower total price than a shorter rental. The synthetic 5-day bilirubin quote changes under this corrected method; the updated amount is recorded in `outputs/demo_results.json`.

### 5.4 Customer total price

The disclosed customer total may include equipment rental, delivery, platform services and other disclosed fees. Refundable deposits are displayed separately and excluded from revenue and commission. The exact delivery-fee collection policy remains configurable.

---

## 6. Booking feasibility and state machine

### 6.1 Hard eligibility gates

A selected listing is eligible only if all mandatory gates pass:

- Owner exists, is active and verified.
- Asset is verified.
- Asset is not in a hard-blocked state (`maintenance`, `quarantine`, `cleaning`, `inspection`, `retired`, `out_of_service`).
- Requested technical capabilities match verified asset capabilities.
- Rental interval is valid and satisfies minimum booking notice.
- The selected asset's calendar is not blocked by another confirmed booking, unexpired hold, maintenance block, or its pre/post buffer.
- Required owner-confirmation policy can be completed.

These are hard gates, not weighted scores. The selected asset ID must remain unchanged across all transitions.

### 6.2 Half-open asset occupancy intervals

For request `j`, define the occupancy interval:

\[
I_j=[s_j-pre_a,\ e_j+post_a).
\]

The interval is half-open: two intervals that touch at one endpoint do not overlap. For two requests `i,j` on the same asset, conflict exists if:

\[
\max(s_i-pre_a,s_j-pre_a)<\min(e_i+post_a,e_j+post_a).
\]

In implementation, pre-start and post-rental buffers are separately configurable. Current synthetic default is `pre_start_buffer_hours = 0`; `prep_buffer_hours` represents post-rental preparation. Minimum notice is a separate rule and is not a substitute for pre-start buffer.

### 6.3 Booking state transitions

The 0.1-F in-memory workflow implements:

```text
requested
  -> feasibility_passed
  -> temporary_hold
      -> [3P requiring owner confirmation] owner_pending
          -> owner_accepted
          -> payment_pending
          -> payment_authorized
          -> confirmed
      -> [1P instant booking] payment_pending
          -> payment_authorized
          -> confirmed

Terminal states:
  owner_rejected
  payment_failed
  hold_expired
  cancelled
  rejected
```

Invariants:

1. The selected asset ID is immutable.
2. A 3P booking requiring owner confirmation must enter a distinct `owner_accepted` state before `payment_pending`.
3. An owned instant-booking request may proceed from `temporary_hold` to `payment_pending` without owner acceptance.
4. `payment_authorized` is a distinct intermediate state; only the `booking_confirmed` transition may move it to `confirmed`.
4. A payment failure, owner rejection, hold expiry or cancellation releases the temporary hold and generates no logistics tasks.
5. `confirmed` is the only state eligible for task generation.
6. After confirmation, the temporary hold is converted into a confirmed asset reservation; the asset remains unavailable through its booking-calendar record.

This is a research-prototype state machine. Production must persist transitions transactionally, use idempotent event handling, and protect temporary holds with database constraints/locks.

### 6.4 Booking-to-logistics mapping

Only confirmed bookings are converted to `confirmed_rentals` records. For each confirmed rental:

- On rental-start date: source pickup (`+load`) then customer delivery (`-load`).
- On rental-end date: customer pickup (`+load`) then owner/depot return (`-load`).

Delivery and return pairs have distinct `pair_id` values and are planned independently on their respective dates. The same vehicle is required for the two stops of a same-day pair, but not across the whole rental period.

---

## 7. Single-day VRPTW routing model

### 7.1 Scope

The routing engine is a deterministic single-planning-day, single-common-depot, homogeneous-fleet VRPTW for small instances. Each task is visited exactly once. Routes start and end at the common depot. Task service-start windows and driver shift bounds are hard constraints. Same-day pickup-delivery pairs use one route and pickup must precede delivery.

Travel times are deterministic Euclidean distance divided by configured average speed. Production must use a road-network travel-time/distance matrix. Mid-route depot reload is not supported in 0.1-F.

### 7.2 Signed stop-level load flow

`load_units` is a positive magnitude. `load_delta` is the signed vehicle-load change:

- `supplier_pickup`: `+load_units`
- `customer_pickup`: `+load_units`
- `customer_delivery`: `-load_units`
- `supplier_return`: `-load_units`

For the ordered stops `t_1,...,t_n` on vehicle `v`:

\[
L_{v,0}=0,
\]

\[
L_{v,k}=L_{v,k-1}+q_{t_k},\quad k=1,...,n,
\]

\[
0\leq L_{v,k}\leq Q_v,\quad k=1,...,n,
\]

\[
L_{v,n}=0.
\]

Here `q_t = load_delta_t`. This is a physical load-flow constraint. It replaces the defective total-positive-load sum. The task generator emits both `load_units` and signed `load_delta`.

If a task consolidates multiple physical assets, its `load_units` must be the sum of those assets' declared `vehicle_load_units`; this mapping must be explicit in the booking/task record. In current synthetic data, each booking task pair moves one asset.

### 7.3 Route objective

For each activated route `v`:

\[
C_v=F_v+c_v^{km}Distance_v+c_v^{hr}ElapsedPaidShiftHours_v.
\]

`Distance_v` is the sum of all route arcs, including depot departure and return. `ElapsedPaidShiftHours_v` is the time from the configured shift start to return to depot, and therefore includes travel, service, waiting and return travel. The synthetic model assumes the driver is paid from shift start, not actual dispatch.

### 7.4 DP route generation and set-partitioning MILP

Pareto-label DP generates feasible route columns for task subsets. A set-partitioning MILP then chooses a subset of columns such that each task is covered exactly once and the number of selected routes does not exceed the number of vehicles.

DP state:

\[
(mask,last)
\]

where `mask` is the visited-task bitmask and `last` is the last task. Under the 0.1-F assumptions, net load and open-pair state are derivable from `mask` because every task has fixed additive `load_delta` and each pair contains exactly one pickup and one delivery.

Dominance at the same state: label `A` dominates label `B` if:

\[
Distance_A\leq Distance_B,\qquad Depart_A\leq Depart_B.
\]

The rationale and assumptions are documented separately in `ROUTING_MODEL_AND_DOMINANCE.md`. The implementation is validated against eight small brute-force oracle instances. This is empirical validation over those instances, not a universal proof for all future model extensions.

A solver status of `optimal` and a zero MILP gap means optimality over the route columns generated by the DP. It does not by itself prove the DP route set is exhaustive for every instance or that the synthetic model is representative of a real operation. Output explicitly records the optimality scope and DP diagnostics.

### 7.5 Current routing limitations

- At most 18 tasks for exact DP route generation.
- Homogeneous vehicles only.
- One common depot.
- No mid-route depot reload.
- No time-dependent travel, traffic, stochastic travel or time-dependent cost.
- No multi-day joint routing; each planning date is solved independently.
- Paid-shift cost begins at shift start.

---

## 8. Financial management-contribution model

### 8.1 Third-party transaction

For 3P asset rental amount `B^S`:

\[
Commission=\tau_c B^S,
\]

\[
SupplierPayout=B^S-Commission.
\]

The platform's management contribution is:

\[
CM^{3P}=Commission+D-C^{delivery}-C^{payment}-C^{support}-C^{risk}.
\]

The current synthetic run treats the delivery-fee collection as gross-principal management contribution and subtracts the actual platform delivery cost. This is a management-accounting convention for the prototype, not an external IFRS/GAAP principal-agent conclusion.

### 8.2 Platform-owned transaction

For owned rental amount `B^O`:

\[
CM^{1P}=B^O+D-C^{delivery}-C^{payment}-C^{support}-C^{maintenance}-C^{capital}-C^{risk}.
\]

Current maintenance/capital example amounts are placeholders. Therefore:

- `economic_comparison_valid = false`;
- `economic_comparison_status = illustrative_arithmetic_not_economic_comparison`;
- lifecycle inputs (acquisition cost, useful life, residual value, discount rate, annual maintenance, idle fraction, insurance, repair distribution, downtime and replacement cycle) remain null/TBD;
- no owned-vs-third-party investment or superiority claim may be made.

An owned-asset NPV requires a full lifecycle model, not the current placeholder contribution arithmetic.

### 8.3 Financial output treatment metadata

Every finance output echoes at least:

- `commission_base_treatment`
- `delivery_fee_treatment`
- `deposit_treatment`
- `refund_treatment`
- `tax_treatment`
- `chargeback_treatment`
- `contribution_measure`
- `economic_comparison_valid`
- `economic_comparison_status`
- `lifecycle_inputs_present`
- `payment_cost_rate`
- `payment_fee_base_toman`

Current synthetic defaults are pinned in `config/scenario.json`:

- Commission base: gross equipment rental only.
- Delivery fee: gross principal for the prototype's management-contribution view.
- Deposit: liability excluded from GMV and revenue.
- Refund, tax and chargeback treatment: none modelled in this synthetic scenario.
- Contribution measure: management contribution, not IFRS revenue.
- Payment processing fee: 0.8% of equipment rental plus delivery fee, identically applied to 1P and 3P examples.

These defaults make the research outputs reproducible; they do not replace commercial contracts, local tax rules or professional accounting judgments.

---

## 9. Synthetic benchmark and validation scope

The current synthetic benchmark contains 10 assets, 4 owners (including the platform), 20 booking requests, 3 identical vehicles and a separate legacy confirmed-rental fixture. Prices, costs, coordinates, time windows, commission and payment-fee rates are invented for software testing only.

The legacy `confirmed_rentals.csv` is retained as a routing regression fixture, not as the only source of confirmed bookings. The demo also exercises the explicit booking state machine for:

- one platform-owned instant-booking request; and
- one third-party request requiring owner acceptance.

Both confirmed requests automatically generate daily tasks for their rental-start and rental-end dates and feed a route solve for each such date.

The routing oracle test suite compares the DP + set-partitioning result to independent exhaustive route/partition enumeration on eight small synthetic instances. These cover multiple pairs, tight windows, waiting-dominant windows, and binding capacity. Mid-route depot reload, heterogeneous vehicles and time-dependent travel are not included because they are unsupported in the 0.1-F formulation.

---

## 10. Decision and research roadmap beyond 0.1-F

1. Replace synthetic fixtures with anonymized operational data and run in shadow mode.
2. Build a multi-day rolling-horizon asset/driver controller, with extensions and early returns.
3. Add lifecycle cost accounting and capital budgeting before comparing owned inventory with third-party supply.
4. Calibrate rental duration, return delay, cancellation, demand and supplier response distributions.
5. Build a discrete-event Digital Twin and backtest policies.
6. Only with adequate data, estimate supplier participation and customer choice models, then study commission policy and marketplace game theory.
7. Introduce stochastic/robust optimization after deterministic baselines and simulator calibration are trustworthy.

The next scientifically defensible milestone is not reinforcement learning or a platform-wide equilibrium solver. It is to validate the 0.1-F mechanics on representative historical data and measure prediction/optimization errors against actual completed operations.
