# MEPO 0.2 — Deterministic Multi-Period Inventory Allocation

**Model ID:** `deterministic_single_category_single_location_multi_period_inventory`  
**Package version:** 0.2.0  
**Purpose:** add a small, auditable multi-period inventory model to the MEPO research kernel.  
**Boundary:** this is an analytical optimization model, not a booking system, marketplace backend, procurement workflow, or dispatch product.

## 1. Decision question

Given a finite planning horizon, a fixed quantity of available equipment, known exogenous arrivals and returns, and a set of deterministic rental-demand cohorts with known start and return periods, how many units of each cohort should be fulfilled to maximize a stated weighted service-priority score without ever making inventory negative?

The model is deliberately limited to:

- one equipment category;
- one geographic location;
- integer equipment units;
- a finite, discrete planning horizon;
- deterministic known demand and rental/return timing;
- known exogenous supply arrivals and returns from rentals already in progress;
- integer partial fulfilment within a cohort;
- no stochastic demand, pricing, commission, procurement decisions, transfers, maintenance downtime, vehicle routing, or Game Theory.

## 2. Time convention

Periods are indexed by `t = 1, ..., T`.

Each demand cohort `k` has:

- `start_period_k`: the period in which its rental starts;
- `return_period_k`: an **exclusive** period in which its units return at the beginning of that period;
- rental occupancy interval `[start_period_k, return_period_k)`.

Therefore, a rental with `start_period = 1` and `return_period = 3` occupies equipment during periods 1 and 2. Its equipment becomes available at the beginning of period 3, before demand starting in period 3 is served.

A return period of `T + 1` means the units return after the planning horizon and do not become available within the modelled horizon.

Exogenous supply arrivals and exogenous returns from rentals that began before the horizon also become available at the **beginning** of their listed period, before new cohort starts in that period.

## 3. Sets and indices

| Symbol | Definition |
|---|---|
| `K` | Set of demand cohorts |
| `T = {1,...,H}` | Planning periods |
| `k` | Demand cohort index |
| `t` | Period index |

One model instance represents exactly one equipment category at one location. Multiple categories or locations require separate model instances in 0.2; cross-category and cross-location substitution is not modelled.

## 4. Parameters

| Parameter | Meaning | Unit / domain |
|---|---|---|
| `I0` | Opening available inventory before period 1 inflows | integer equipment units, `>= 0` |
| `arrivals_t` | Known external supply arrivals at beginning of period `t` | integer units, `>= 0` |
| `returns_t` | Known returns from rentals started before the horizon | integer units, `>= 0` |
| `demand_k` | Demand quantity in cohort `k` | integer units, `> 0` |
| `s_k` | Cohort rental start period | integer, `1 <= s_k <= H` |
| `e_k` | Exclusive return period | integer, `s_k < e_k <= H+1` |
| `w_k` | Management-defined fulfilment priority score per unit | finite real, `> 0` |

`w_k` is a dimensionless management service-priority score. It is **not money, medical urgency, clinical severity, or a diagnosis-based score**. The priority weight is required explicitly; it is never silently defaulted. If all cohorts should be treated equally, set every `w_k = 1`.

`arrivals_t` and `returns_t` are inputs, not decisions. The model does not decide whether to buy, lease, transfer, or request additional units. Multiple optimal allocations may exist when priority scores tie; 0.2 does not impose a secondary tie-breaker.

## 5. Decision variables

`x_k` = integer number of units fulfilled from demand cohort `k`.

`I_t` = integer available inventory at the end of period `t`, after the period's known inflows/returns and after accepted cohorts starting in period `t` have been allocated.

Domains:

\[
0 \le x_k \le demand_k, \quad x_k \in \mathbb{Z}
\]

\[
I_t \ge 0, \quad I_t \in \mathbb{Z}
\]

Partial fulfilment is allowed in whole equipment units. If a business later requires all-or-nothing cohort acceptance, introduce binary cohort variables as a separately specified extension.

## 6. Objective

Maximize the weighted number of fulfilled demand units:

\[
\max \quad \sum_{k\in K} w_k x_k
\]

The objective unit is `weighted_fulfilled_demand_units`, not Toman. No revenue, commission, cost, contribution margin, or NPV is calculated in this model.

## 7. Inventory balance

For each period `t`:

\[
I_t = I_{t-1} + arrivals_t + returns_t
      + \sum_{k:e_k=t}x_k - \sum_{k:s_k=t}x_k
\]

where `I_0` is the opening inventory parameter.

Equivalent linear form for a MILP:

\[
I_t - I_{t-1} + \sum_{k:s_k=t}x_k - \sum_{k:e_k=t}x_k
= arrivals_t + returns_t
\]

For period 1, replace `I_0` on the left-hand recurrence with the parameter `initial_available_units` on the right-hand side.

Non-negativity of every `I_t` prevents more units being rented than are available at any point in the horizon. Returns from accepted cohorts are only credited in their exclusive return period. This balance assumes that a unit returned at the beginning of a period can be re-rented in that same period; no within-period cleaning/inspection lag is modelled in 0.2.

## 8. Hand-calculated toy instance

Opening inventory: one unit. No external arrivals or returns. Four periods.

| Cohort | Demand | Start | Return (exclusive) | Priority weight |
|---|---:|---:|---:|---:|
| A | 1 | 1 | 3 | 10 |
| B | 1 | 2 | 4 | 1 |
| C | 1 | 3 | 4 | 2 |

The optimal allocation is `x_A=1`, `x_B=0`, `x_C=1`, giving objective `10 + 2 = 12`.

Inventory balance:

| Period | Opening | Accepted returns | New arrivals / exogenous returns | Accepted starts | Closing |
|---|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 0 | 1 (A) | 0 |
| 2 | 0 | 0 | 0 | 0 (B rejected) | 0 |
| 3 | 0 | 1 (A) | 0 | 1 (C) | 0 |
| 4 | 0 | 1 (C) | 0 | 0 | 1 |

This solution is hand-checkable: B cannot be fulfilled because A occupies the only unit in period 2. A returns at the beginning of period 3, enabling C to start in that period.

## 9. Solver and optimality claim

Implementation uses `scipy.optimize.milp` with the HiGHS backend. The formulation is a finite integer linear program. When the solver reports an optimal termination, the claim is global optimality for this deterministic integer inventory-balance formulation and the supplied input data.

This does not prove that the data are calibrated, the priority weights are normatively appropriate, or that the model captures all real-world rental operations. If a time limit ends with an incumbent, the result status is `feasible_limit` and no global optimality claim is made.

## 10. Input contract and validation

The Pydantic input schema rejects:

- missing identifiers or duplicate cohort IDs;
- Boolean values used as integers or numeric weights;
- non-integer demand/arrival/return quantities;
- negative opening stock, arrivals, returns or demand quantities;
- non-finite, zero or negative priority weights;
- start periods outside the horizon;
- return periods not strictly after start or beyond `H+1`;
- arrival/return arrays whose lengths do not equal the planning horizon;
- unknown input fields.

Every run records model/version, status, objective unit, optimality scope, assumptions, limitations, solver/backend version, input/config hashes, termination status and solver gap where available.

## 11. Independent validation

The module contains:

1. a hand-calculated three-cohort example with known optimum 12;
2. period-by-period inventory-balance checks;
3. eight small integer instances compared against an independently coded exhaustive enumeration of all feasible fulfilment vectors;
4. adversarial input-contract tests for invalid integer, sign, period, Boolean and non-finite values;
5. a test proving a changed priority parameter changes the run input hash.

The exhaustive oracle validates the formulation on those small instances. It does not replace empirical validation or future out-of-sample testing.

## 12. Out of scope and next extensions

Not included: purchasing decisions, external supplier capacity decisions, asset lifecycle costs, inventory holding costs, storage limits, cleaning/inspection lead time, repair downtime, transfers, multiple categories/locations, stochastic demand/returns, customer choice, price elasticity, commission response, routing, or Game Theory.

The next logical extension after 0.2 is to add **explicit, separately parameterized supply options** (owned purchase, supplier marketplace capacity, or contracted rental) only after their cost, timing and availability assumptions are specified. That later model must preserve the separation between transaction contribution, asset lifecycle NPV and platform-level cash flow.
