# MEPO 0.8.0 — Verification Record

**Verification date:** 2026-12-20  
**Python:** 3.13.5  
**pytest:** 9.0.2  
**SciPy:** 1.17.0  
**MILP backend:** HiGHS 1.8.0

The full 215-test suite was executed in five independent pytest batches because the execution environment terminates some longer single-shell commands. All five batches completed with exit code 0; no tests were skipped or deselected across the batches.

| Batch | Scope | Tests | Result | Runtime |
|---|---|---:|---|---:|
| A | 0.1-G contracts, booking finance/workflow, choice, data generation, demand | 67 | Passed | 24.26 s |
| B | Estimation contracts, real-data pipeline/validator, templates/demo, duration, supplier reliability | 48 | Passed | 15.79 s |
| C | Route exhaustive oracle, routing, integrated stochastic/robust sourcing | 32 | Passed | 3.91 s |
| D | Inventory optimization | 33 | Passed | 3.22 s |
| E | Deterministic asset portfolio economics | 35 | Passed | 3.30 s |
| **Total** | **All 18 test modules** | **215** | **215 passed** | **50.48 s** |

## MEPO 0.8-specific checks

- `tests/test_stochastic_sourcing.py`: 19 passed.
- Independent robust probability-allocation enumeration matches the MILP result on the bounded toy instance.
- Degenerate probability intervals reproduce nominal stochastic behavior.
- The service chance constraint passes its feasible-boundary test and rejects an over-budget failure-probability bound.
- Fixed purchase quantities remain fixed during full-state evaluation and are checked against segment bounds and the capital budget.
- CLI help for the assembler and robust scenario runner executes successfully.
- The 8 sourcing JSON Schemas were regenerated; all 42 project schemas are present.
- The synthetic 21-day example was rebuilt and solved to optimal status with zero reported MIP gap.
- `git diff --check` passed before commit.

## Scope of verification

A passing test suite verifies the implemented code against its tests and small independent oracles. It does not validate real-market demand, scenario probabilities, probability ambiguity bounds, medical suitability, actual purchase economics, or the quality of analyst-created joint states. All 0.8 demonstration inputs and outputs are synthetic.
