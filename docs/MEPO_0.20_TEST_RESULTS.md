# MEPO 0.20 — Verification Results

## Scope

Verification covers the repairable-asset reliability estimator adapter, per-asset policy contracts, recurrent in-rental failure and repair events, owner/platform repair-cost attribution, post-return asset/owner capacity blocking, legacy simulation compatibility, CSV assembly, output schemas and the synthetic end-to-end demo.

## New and focused tests

- `tests/test_reliability_aware_simulation.py`: 13 tests.
- `tests/test_simulation_reliability_adapter.py`: 6 tests, including the estimator CSV/JSON CLI integration path.
- `tests/test_event_simulation.py`: 52 tests after schema regeneration.

The full repository suite completed in one process with both supported launchers:

| Command | Result |
|---|---:|
| `python -m pytest -q` | 433 passed, 0 failed, 0 skipped (24.81 s) |
| `pytest -q` | 433 passed, 0 failed, 0 skipped (24.55 s) |

No tests are intentionally skipped by the 0.20 implementation.

## Synthetic demonstration

The stored demo uses the synthetic 0.19 reliability fixture (three assets) and explicitly synthetic repair costs, repair cost bearers, a third-party owner mapping, response delay and post-repair checks. Forty replications are run for the reliability-enabled configuration and for a same-seed failure-disabled control. A deterministic seed search selects one single-replication event trace containing at least one failure.

All demo values are software fixtures, not observed market reliability, repair costs, owner SLA commitments, clinical outcomes or procurement evidence. The exact seeds, source hash and scenario hash are written to `outputs/0.20/reliability_aware_demo/experiment_manifest.json`.

## Engineering checks

- `python -m examples.economics.run_reliability_maintenance_demo`: passed.
- `python -m examples.simulation.build_asset_reliability_policies --help`: passed.
- `python -m examples.simulation.assemble_simulation_config --help`: passed.
- `python -m examples.simulation.run_simulation --help`: passed.
- `python scripts/export_simulation_schemas.py`: passed; 105 JSON Schemas exist across the repository.
- 49 CSV templates and 9 JSON templates are present across the repository.
- `python -m compileall -q mepo examples scripts tests`: passed.
- Editable install and version import (`mepo.__version__ == 0.20.0`): passed.
- All JSON Schemas pass Draft 2020-12 meta-schema checks; the policy, economics-input, scenario and simulation-report example payloads validate against their published contracts.
- `git diff --check`: passed at final commit.

See the final response for exact full-suite counts and any environment limitation.
