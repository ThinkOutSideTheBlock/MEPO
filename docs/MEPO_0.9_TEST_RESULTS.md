# MEPO 0.9.0 — Verification Record

## Implementation checks

- Editable install: `python -m pip install --no-build-isolation --no-deps -e .` — passed; package metadata reports 0.9.0.
- `python -m compileall -q mepo/simulation examples/simulation scripts/export_simulation_schemas.py` — passed.
- `python -m scripts.export_simulation_schemas` — generated seven JSON Schemas.
- Synthetic three-policy experiment — 100 independent replications per policy, seed 20261220, common random numbers enabled; outputs include input hash and software versions in `outputs/0.9/experiment_manifest.json`.
- JSON-input CLI — passed for three replications and for a one-replication event trace.
- Input and report JSON Schema validation — passed in `tests/test_event_simulation.py`.

## Test suite

All **237 collected tests passed** in separately executed groups:

| Group | Tests | Result |
|---|---:|---|
| Core contracts, booking, choice and demand | 67 | Passed |
| Estimation contracts | 25 | Passed |
| Real-data pipeline, templates and 0.9 simulation | 5 + 3 + 22 = 30 | Passed |
| Inventory and portfolio optimization | 68 | Passed |
| Duration, routing, stochastic sourcing and supplier estimation | 47 | Passed |
| **Total** | **237** | **All passed** |

A single-process full-suite run hit the execution environment's 300-second timeout. The same complete set of test files was then executed in the separate groups above, each ending with a successful pytest exit. Do not interpret the timed-out monolithic invocation as a pass.

## New 0.9 simulation tests

The 22 new tests cover deterministic reproducibility, zero arrivals, no-purchase outside option, zero-capacity listing, no response, pre-response cancellation/offer withdrawal, accepted-owner no-show, physical capacity and active rental censoring, common random numbers, request safety limit, invalid probability mass, missing/orphan supplier policy, synthetic setup, no Listing substitution in event logs, event-log size guard, policy comparison constraints, non-negative seeds, JSON Schema conformance, CSV assembler round-trip and strict header validation.

## Synthetic demonstration outputs

`outputs/0.9/policy_comparison.json`, `.csv`, `_report.md` and `experiment_manifest.json` are synthetic software-validation artifacts only. Their contribution figures exclude acquisition capex and fixed ownership carry, so they are not investment recommendations or NPV comparisons.
