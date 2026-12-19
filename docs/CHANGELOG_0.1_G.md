# MEPO 0.1-G Changelog

## Scope

0.1-G is a mathematical-integrity and data-contract hardening release. It does not add an optimization model and does not implement the marketplace product.

## Changes

- Added canonical Pydantic contracts for route tasks, vehicles, locations, rental inputs, booking calendar records, financial inputs and policy.
- Rejected NaN/Inf, Boolean-as-number values, negative service/cost/buffer/capacity inputs, invalid time windows and inconsistent signed load semantics.
- Required explicit status on rental and booking-calendar records; provisional states require an expiry timestamp and an evaluation clock.
- Removed silent zero-default behavior from financial expense/fee inputs: inputs must be supplied deliberately, including explicit zeroes.
- Added deterministic input/config SHA-256 provenance hashes to model-run metadata; raw routing input payloads are not copied into diagnostics.
- Recorded both SciPy and bundled HiGHS versions in routing metadata.
- Added audit-only route-column exposure for small instances and strengthened eight exhaustive-oracle tests to compare full route-column set/cost coverage as well as the final MILP objective.
- Added a hand-calculated two-stop routing case with a known 144 Toman objective.
- Preserved marginal-tier owned pricing and exhaustive monotonicity checks.
- Implemented distinct gross-principal/net-pass-through delivery-fee arithmetic classification and financial output schema validation.
- Kept illustrative booking workflow code outside the analytical package under `examples/`.
- Added strict validation for `temporary_hold_minutes`: finite positive integer only.
- Updated governance and documentation to make MEPO's research-kernel scope authoritative.

## Validation

- 62 tests pass through both `pytest -q` and `python -m pytest -q`.
- Eight exhaustive routing oracle cases pass.
- Both financial example outputs pass the JSON Schema.
- Synthetic data regeneration and demo execution pass.

## Limitations

- A fully isolated network-enabled virtual-environment install could not be verified in the sandbox due unavailable package-index DNS. Editable install succeeded in the pre-provisioned environment.
- No empirical model calibration, stochastic optimization, experiment runner, digital twin, lifecycle investment comparison, or production integration is included.
