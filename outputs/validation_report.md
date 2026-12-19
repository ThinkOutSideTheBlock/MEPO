# MEPO 0.1-G — Validation Report

**Milestone:** Mathematical Integrity & Data Contracts  
**Project type:** Optimization research kernel (not a marketplace product)  
**Validation date:** 19 December 2026  
**Version:** 0.1.7  
**Status:** Research-kernel hardening checks passed in the recorded environment; no production or investment certification.

## 1. Executive result

| Check | Result |
|---|---:|
| `pytest -q` | **62 passed** |
| `python -m pytest -q` | **62 passed** |
| Editable install in the available controlled environment | **PASS** |
| Full synthetic-data regeneration | **PASS** |
| `run_demo.py` | **PASS** |
| Financial output JSON Schema validation | **2 / 2 PASS** |
| Owned rate-card checks | **3 categories × configured regions × 1–60 days PASS** |
| Exhaustive routing oracle | **8 / 8 PASS** |
| Hand-calculated routing toy case | **PASS** |

The exhaustive-oracle tests now compare both (a) the complete set of DP-generated feasible route columns and their minimum costs, and (b) the final set-partitioning objective, against independent permutation-based enumeration for the supported small cases.

## 2. Validation environment

- Python: 3.13.5
- Platform: Linux x86_64
- NumPy: 2.3.5
- SciPy: 1.17.0
- Bundled HiGHS: 1.8.0
- Pydantic: 2.13.5
- pytest: 9.0.2
- jsonschema: 4.26.0
- MEPO package: 0.1.7

Dependencies are pinned in `constraints.txt`. `python -m pip install --no-build-isolation -c constraints.txt -e '.[test]'` succeeded in the pre-provisioned environment. Both pytest entry points then passed.

A separate fully isolated virtual environment could not complete dependency/build-backend installation because package-index DNS/network access was unavailable in the execution sandbox. This is an environment limitation, not a passing clean-isolated-install claim. A network-enabled clean-venv installation remains to be repeated outside this sandbox.

Exact package versions are recorded in `outputs/environment.txt`.

## 3. Scope and contract hardening

The 0.1-G release is a hardening milestone only. It does not add a new optimization model or implement the medical-equipment marketplace.

Implemented checks include:

- Pydantic contracts at core analytical boundaries for routing tasks, vehicles, locations, rental records, calendar records, financial inputs and financial policy.
- NaN and positive/negative infinity rejection.
- Boolean-as-number rejection, while numeric strings from CSV adapters remain normalizable through the input contracts.
- Non-negative service durations, ordered time windows and rental intervals, positive capacities and load magnitudes, signed load/task-type consistency, non-negative route cost coefficients, and positive finite speed.
- Explicit status requirements; missing rental/calendar status never implies `confirmed`.
- Provisional calendar states require an expiry timestamp and evaluation time. Expired provisional holds no longer block availability.
- `temporary_hold_minutes` must be a finite positive integer; booleans, NaN/Inf, zero, negatives and fractional values are rejected.
- Required explicit financial expense/fee inputs. Missing costs no longer silently become zero; a deliberate zero must be supplied as `0`.
- Stable input/config SHA-256 hashes in model-run metadata. Routing diagnostics contain hashes rather than duplicating raw input records.
- The illustrative booking state-machine code remains under `examples/`; it is not imported by the analytical `mepo` package.

## 4. Routing validation

### 4.1 Current formulation scope

The routing model remains a deterministic, single-day, single-common-depot VRPTW for a homogeneous fleet, with static Euclidean travel, fixed service durations, free waiting, hard time windows, linear shift-based driver cost and no mid-route reload.

Physical vehicle capacity is enforced with signed stop-level load flow:

\[
L_{v,0}=0,\qquad L_{v,k}=L_{v,k-1}+q_{t_k},\qquad 0\leq L_{v,k}\leq Q_v,\qquad L_{v,n}=0.
\]

Each task has a fixed positive `load_units` magnitude and a signed `load_delta` set at task generation. Pickup tasks have positive deltas; delivery/return tasks have negative deltas.

### 4.2 Hand-calculated toy instance

The two-stop toy route has:

- depot → pickup: 1 km;
- pickup → delivery: 1 km;
- delivery → depot: 2 km;
- total distance: 4 km;
- speed: 60 km/h, so paid elapsed time is 4 minutes;
- activation cost: 100 Toman;
- distance cost: 10 Toman/km;
- driver cost: 60 Toman/hour.

Expected objective:

\[
100 + 4(10) + \frac{4}{60}(60)=144.
\]

The solver returns 144 Toman within numerical tolerance.

### 4.3 Exhaustive route-column oracle

Eight small instances cover multiple pickup-delivery pairs, binding capacity, tighter time windows, waiting-dominant windows and different task spreads. For each case:

1. The oracle enumerates all pair-complete subsets and all valid task permutations.
2. It applies pickup-before-delivery, time-window, shift, signed load and return-to-depot feasibility checks.
3. It records the minimum feasible route cost for each task subset.
4. The DP audit mode exposes generated columns for these small test instances.
5. The test asserts exact equality of the feasible task-subset column sets and cost equality per column.
6. The set-partitioning MILP objective is compared with the independently enumerated fleet partition optimum.

Result: **8/8 cases pass**.

This is bounded evidence for the stated assumptions, not a proof for arbitrary instances or future extensions. The reported `optimal` status and zero MILP gap remain scoped to the DP-generated route columns. Mid-route reload, multi-depot routing, heterogeneous vehicles, breaks, time-dependent traffic/costs, stochastic travel and multi-day joint routing are unsupported.

### 4.4 Synthetic demo route

The separately maintained 12-task legacy routing fixture is solved as follows:

| Metric | Result |
|---|---:|
| Solver status | optimal over generated DP columns |
| MILP gap | 0.0 |
| Objective | 893,882.30 synthetic Toman |
| Vehicles used | 1 |
| Stops | 12 |
| Total distance | 62.1941 km |
| Maximum simultaneous load | 7.0 units |
| Vehicle capacity | 7.0 units |

This is a synthetic test result. It is not a real-world transport-cost estimate or a measured business saving.

## 5. Pricing and financial validation

### 5.1 Owned rate card

Owned pricing uses marginal-tier rates. The validator checks every configured category and region for rental durations 1–60 days (or configured maximum):

\[
P(d+1)\geq P(d),\qquad \frac{P(d)}{d}\geq\frac{P(d+1)}{d+1}.
\]

All configured values pass. The tests also check non-finite and Boolean rate-card inputs and invalid monotonic configurations.

The five-day synthetic owned bilirubin quote is 1,561,600 Toman. This is a synthetic rate-card result, not a market recommendation.

### 5.2 Finance

Financial output is explicitly a **management-contribution measure**, not IFRS/GAAP revenue recognition or a principal-agent conclusion.

- Third-party asking price remains an owner-set input; commission applies to the configured equipment-rental base.
- Platform-owned rental revenue is calculated without charging itself a commission.
- Delivery treatment (`gross_principal` vs `net_pass_through`) changes the arithmetic classification, not only the output label.
- Refundable deposits are excluded from GMV/revenue/contribution and shown separately as liabilities.
- Refund, tax and chargeback treatments unsupported in this synthetic milestone are rejected by the policy contract.
- Payment fee rate/base are explicit and consistent across the synthetic 1P and 3P examples.
- Financial inputs require explicit costs and fees. A zero cost is allowed only when provided explicitly.
- `economic_comparison_valid=false`; owned-asset lifecycle inputs remain null/TBD. No 1P-vs-3P investment conclusion is supported.

Both `owned_finance_example` and `third_party_finance_example` pass `financial_output_schema.json` (**2/2**).

## 6. Booking-feasibility and scenario evidence

The synthetic batch evaluates 20 customer-selected listing requests. Sixteen pass asset-level eligibility/calendar checks and four are blocked by recorded conditions. Passing this analytical check is not equivalent to a confirmed commercial booking.

A separate two-booking example runs through the illustrative in-memory state machine, then task generation and single-day routing. It generates 2 tasks on each of four planning dates:

- 2027-01-09
- 2027-01-10
- 2027-01-11
- 2027-01-13

Each date's two-task route is solved in the synthetic scenario. This is an example adapter demonstrating analytical transformations, not production workflow code or a booking service.

## 7. What 0.1-G does not establish

0.1-G does not certify:

- production booking, payment, payout, database concurrency or dispatch;
- actual road-network ETAs or operational feasibility of a real fleet;
- medical-device safety/clinical suitability;
- external accounting recognition under IFRS/GAAP;
- complete owned-asset lifecycle economics or buy-vs-marketplace investment decisions;
- empirical demand, customer choice, supplier response or strategic commission optimization;
- universal route-column completeness beyond the documented assumptions and tested small cases;
- an experiment runner, immutable artifact registry or digital twin.

## 8. Acceptance status

All 0.1-G hardening criteria G-01–G-17 are marked PASS in `docs/MEPO_0.1_G_ACCEPTANCE_CRITERIA.md`, except that fully isolated network-enabled dependency installation is expressly recorded as an environment-limited follow-up rather than claimed complete.

## 9. Next research step

The next model is **MEPO 0.2 — deterministic multi-period inventory bridge**: one equipment category, one location, finite horizon, known demand and known rental/return timing, no stochasticity and no pricing/Game Theory. It must have a hand-calculated toy instance and an independent oracle before it is treated as part of the research kernel.
