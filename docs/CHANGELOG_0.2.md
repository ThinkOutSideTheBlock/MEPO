# MEPO 0.2.0 Changelog

## Scope

Adds the first deterministic multi-period inventory model. MEPO remains a research/optimization kernel and does not implement the medical-equipment marketplace.

## Added

- Canonical Pydantic contracts for one-category, one-location finite-horizon inventory scenarios and rental demand cohorts.
- Integer allocation variables for partial cohort fulfilment and integer end-of-period inventory.
- Deterministic exogenous supply arrivals and returns.
- Exclusive return-period convention: rentals occupy `[start_period, return_period)` and returns are available at the beginning of the exclusive return period.
- SciPy/HiGHS MILP implementation with explicit optimality scope and input/config hashes.
- Hand-calculated toy case with objective score 12.
- Eight independent exhaustive-enumeration oracle cases and adversarial input validation tests.

## Explicitly not added

- Purchase/procurement decisions, multiple categories or locations, stochastic demand, asset lifecycle economics, pricing, supplier response, commission optimization, Game Theory, routing integration, digital twin, or production platform code.
