# MEPO 0.23 — Test and Verification Results

## Automated regression

- Collected: **505 tests across 37 test modules**.
- `python -m pytest -q`: **505 passed, 0 failed, 0 skipped**, executed in seven independent groups because the single-process run hit the execution time limit in this environment. Group results: 57 + 100 + 40 + 59 + 98 + 68 + 83 = 505.
- `pytest -q`: **505 passed, 0 failed, 0 skipped**, independently repeated in the same seven module groups with the same counts.
- New 0.23 test module: **26 passed**.

## Engineering checks

- Editable install: passed; package version `0.23.0`.
- `python -m compileall -q mepo examples scripts tests`: passed.
- Stochastic planner CLI `--help`: passed.
- Synthetic stochastic spare demo: `optimal`; common regular order is two OXY filters; the disruption scenario uses two emergency units while the normal scenario uses none.
- CLI JSON round-trip and CSV output generation: passed.
- All **134** published JSON Schemas passed `Draft202012Validator.check_schema`.
- Result payload validated against `stochastic_spare_planning_result.schema.json`.

## Interpretation boundaries

All 0.23 demo probabilities, corrective part demands, supplier delivery shocks, prices, lead times, inventory quantities and shortage penalties are synthetic software fixtures. Passing tests validates implementation behavior under declared contracts; it does not validate supplier probabilities, real spare consumption or economic performance. See `MEPO_0.23_STOCHASTIC_SPARE_RECOURSE.md` for the exact two-stage/perfect-information scope and limitations.
