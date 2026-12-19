# MEPO 0.2.0 — Validation Report

**Project type:** optimization research kernel / decision laboratory  
**Validation date:** 19 December 2026  
**Status:** deterministic inventory bridge implemented and validated on hand-calculated and small exhaustive-oracle instances; no production or investment certification.

## 1. Executive result

| Check | Result |
|---|---:|
| `python -m pytest -q` | **95 passed** |
| `pytest -q` | **95 passed** |
| Editable install in available controlled environment | **PASS** |
| Deterministic inventory toy | **PASS**, objective score 12 |
| Inventory exhaustive allocation oracle | **8 / 8 PASS** |
| Routing exhaustive route-column oracle (inherited 0.1-G) | **8 / 8 PASS** |
| Inventory input JSON Schema | **PASS** |
| Inventory output JSON Schema | **PASS** |
| Inherited 0.1-G synthetic data generation and demo | **PASS** |

The inventory model is a new model in 0.2.0. The inherited routing/finance/feasibility example remains separate and is not connected to the inventory allocation decision in this milestone.

## 2. Environment and reproducibility

- Python: 3.13.5
- NumPy: 2.3.5
- SciPy: 1.17.0
- Bundled HiGHS: 1.8.0
- Pydantic: 2.13.5
- pytest: 9.0.2
- jsonschema: 4.26.0
- MEPO package: 0.2.0

Dependencies are pinned in `constraints.txt`. Editable installation succeeded in the pre-provisioned controlled environment using `python -m pip install --no-build-isolation -c constraints.txt -e '.[test]'`. A completely isolated clean-venv dependency download could not be completed because package-index DNS/network access was unavailable in this execution sandbox; it is not claimed as verified.

## 3. New model: deterministic multi-period inventory allocation

### Scope

- one equipment category and one location;
- finite discrete planning horizon;
- known integer opening inventory, exogenous arrivals and exogenous returns;
- deterministic rental demand cohorts with known quantities, start periods and exclusive return periods;
- integer partial cohort fulfilment;
- no procurement decisions, inter-location transfers, pricing, commission, maintenance downtime, routing, stochasticity or Game Theory.

### Formulation

For every period `t`:

\[
I_t = I_{t-1} + arrivals_t + returns_t
      + \sum_{k:e_k=t}x_k - \sum_{k:s_k=t}x_k
\]

with `0 ≤ x_k ≤ demand_k`, integer `x_k`, integer `I_t ≥ 0`, and a weighted demand-fulfilment objective `max Σ w_k x_k`.

A rental occupies `[start_period, return_period)`. Returns become available at the beginning of the exclusive return period, before new cohort starts in that period. Priority weights are required explicitly and are management service scores, not money or clinical urgency.

### Hand-calculated instance

Opening stock is one unit; there are four periods and three cohorts:

| Cohort | Demand | Start | Return exclusive | Weight |
|---|---:|---:|---:|---:|
| A | 1 | 1 | 3 | 10 |
| B | 1 | 2 | 4 | 1 |
| C | 1 | 3 | 4 | 2 |

The solver returns A=1, B=0, C=1, objective score 12, and closing inventories `[0, 0, 0, 1]`. The result matches the hand calculation.

### Independent exhaustive oracle

Eight small instances enumerate every possible integer fulfilment vector, independently compute period-by-period stock balance, and compare the best feasible weighted objective with the MILP result. **All 8/8 pass.** A separate sensitivity case changes cohort B's priority weight from 1 to 13 and changes the optimum from A+C (score 12) to B only (score 13). This demonstrates policy sensitivity; it does not establish that either weight is normatively appropriate. These are bounded exact checks of the deterministic formulation, not evidence about empirical calibration or larger model families.

### Input and output contracts

Pydantic contracts reject unknown fields, duplicate cohort IDs, invalid horizon/return periods, missing priority weights, Boolean or non-integer inventory quantities, non-finite/non-positive weights, invalid flow arrays, and invalid solver controls. Canonical JSON Schemas are in `schemas/inventory_scenario.schema.json` and `schemas/inventory_plan.schema.json`; both validate the toy input and produced output.

Each result includes solver termination, objective unit, optimality scope, assumptions, limitations, SciPy/HiGHS version, input hash and config hash. `optimal` means global optimum of this stated deterministic integer inventory-balance MILP for the supplied input only.

## 4. Inherited 0.1-G models

The 0.1-G contracts, feasibility analysis, owner-set third-party price handling, owned marginal-tier price validation, management contribution calculation and small single-day VRPTW remain in the package. The inherited 12-task routing fixture still solves with one vehicle, 12 stops, 62.1941 km and synthetic objective 893,882.30 Toman. This is a separate routing fixture; it is not the inventory model's output or a measured business saving.

The inherited routing model remains scoped to one common depot, homogeneous fleet, static Euclidean travel, fixed service, free waiting, shift-based linear driver cost and DP-generated route columns. Its 8-case route-column oracle remains a bounded test, not a universal dominance proof.

## 5. What 0.2.0 does not establish

0.2.0 does not establish:

- empirical demand or return distributions;
- correct or normatively approved service-priority weights;
- procurement, purchase quantity, supplier capacity, or owned-vs-third-party portfolio decisions;
- asset lifecycle NPV, working capital or capital budgeting;
- cleaning/inspection/maintenance lead times or asset heterogeneity;
- multi-category or multi-location stock transfers;
- stochastic, robust, simulation, Game Theory or commission optimization;
- production marketplace, booking, payment or live dispatch capability.

## 6. Next research step

The next meaningful model should add explicit supply alternatives and asset lifecycle economics only after the deterministic inventory bridge is accepted. Keep transaction contribution, platform-level cash flow and asset-level NPV as separate accounting/model objects. No empirical parameters or supplier-response curves should be invented.
