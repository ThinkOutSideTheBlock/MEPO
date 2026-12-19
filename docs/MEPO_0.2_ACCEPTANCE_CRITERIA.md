# MEPO 0.2 — Acceptance Criteria

**Milestone:** Deterministic multi-period inventory bridge  
**Scope:** one equipment category, one location, finite horizon, known demand and returns; no stochasticity, pricing, procurement or Game Theory.

| ID | Criterion | Evidence | Status |
|---|---|---|---|
| I-01 | Scenario schema requires category, location, horizon, opening inventory, period flows and demand cohorts. | `InventoryScenario` | PASS |
| I-02 | Inventory quantities and periods are strict integers; Boolean and float substitutes are rejected. | `test_demand_units_must_be_strict_nonnegative_integer`; schema tests | PASS |
| I-03 | Priority weights are finite, strictly positive and explicitly supplied (no hidden default). | `test_priority_weight_must_be_positive_finite` | PASS |
| I-04 | Cohort IDs are unique; start and exclusive return periods are within horizon. | inventory contract tests | PASS |
| I-05 | Period flow arrays have exactly the horizon length and non-negative integer values. | Pydantic validators | PASS |
| I-06 | Inventory balance is enforced per period and closing stock is non-negative. | solver formulation and 8 oracle cases | PASS |
| I-07 | Rental returns become available at the beginning of the exclusive return period. | `test_returns_are_available_at_beginning_of_exclusive_return_period` | PASS |
| I-08 | Exogenous supply arrivals and existing-rental returns are applied at period opening. | `test_exogenous_arrivals_and_returns_are_applied_at_period_open` | PASS |
| I-09 | A hand-calculated toy instance returns objective score 12 and allocation A=1, B=0, C=1. | `test_hand_calculated_toy_accepts_a_and_c_not_b` | PASS |
| I-10 | Solver objective matches an independent exhaustive allocation oracle on 8 small instances. | `test_eight_exhaustive_oracle_instances` | PASS |
| I-11 | Output exposes accepted/unmet units, period balances, solver status, scope and provenance hashes. | `InventoryPlan`, run metadata and output schema test | PASS |
| I-12 | Time limit and MIP gap reject Boolean, non-finite and invalid values. | `test_time_limit_rejects_invalid_values`; `test_mip_gap_rejects_invalid_values` | PASS |
| I-13 | Canonical JSON input/output schemas validate the toy scenario and model result. | `test_canonical_json_schemas_validate_toy_input_and_result` | PASS |
| I-14 | Result object validates period continuity, inventory flow reconciliation and objective-score reconciliation. | `InventoryPlan` output validators and `test_result_contract_rejects_broken_period_continuity` | PASS |
| I-15 | A priority-weight sensitivity case changes the optimal allocation as expected. | `test_priority_weight_sensitivity_changes_the_optimal_allocation` | PASS |

## Scope disclaimer

Passing these criteria validates the coded deterministic single-category/single-location formulation on its contract and test cases. It does not validate empirical demand, priority policy, real-world cleaning delays, asset heterogeneity, procurement, investment decisions, stochastic performance or marketplace strategy.
