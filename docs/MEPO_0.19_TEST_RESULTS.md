# MEPO 0.19.0 — Verification Results

## Test collection

`python -m pytest --collect-only -q` collected **414 tests** across 32 test modules.

## Automated tests

The complete suite was executed in bounded module groups because a single-process run repeatedly timed out in this environment after partial progress. No test was intentionally skipped. The successful grouped runs were:

| Group | Scope | Passed |
|---|---|---:|
| 1 | reliability, maintenance decisions, lifecycle economics and end-to-end synthetic demo | 28 |
| 2 | transfer routing, geographic rebalancing, integrated operations, multi-category and multi-trip scheduling | 85 |
| 3 | exhaustive route oracle, routing and stochastic sourcing | 38 |
| 4 | core contracts, booking finance/workflow, choice estimation and deterministic data generation | 57 |
| 5 | demand/estimation contracts, validator, duration, supplier and temporal/transfer calibration | 79 |
| 6 | real-data estimation pipeline, templates/demo and discrete-event simulation | 59 |
| 7 | inventory and portfolio models | 68 |
| **Total** | **all collected tests** | **414** |

The new 0.19 reliability/maintenance/demo group passed **28 tests**. The relevant existing integrated-operations and route groups passed 85 and 38 tests respectively.

A monolithic `python -m pytest -q` run did not finish within the execution budget and was not counted as a full-suite pass. The grouped module runs above cover the complete collected suite. The `pytest` console launcher was independently verified on the 0.19 reliability/lifecycle group (28 tests), integrated-operation group (85 tests), route group (38 tests), and core-contract module (22 tests); it was not used to claim one monolithic all-suite pass.

## Engineering checks

- Editable installation: passed; package version reports `0.19.0`.
- `python -m compileall -q mepo examples scripts tests`: passed.
- Both new CLI `--help` invocations: passed.
- Synthetic end-to-end demo: passed and exercised both public CSV/JSON CLI pipelines.
- All **103** repository JSON Schemas passed Draft 2020-12 schema validation.
- Reliability and maintenance CLI output JSON documents validated against their published schemas.
- `git diff --check`: passed before commit.

## Synthetic demonstration

The deterministic demo contains three assets, five service events, four repair starts and two pooled groups over a six-month synthetic observation window. The maintenance decision example chooses the repair alternative for `OXY-A1` under the declared synthetic costs, a 24-month horizon and a 95% expected-availability floor.

These are generated software fixtures only. They are not evidence of actual asset reliability, repair economics, replacement economics, or a real maintenance recommendation.

## Interpretation boundaries

- Failure events are repair starts; duplicate work orders for one root-cause incident can inflate the failure count.
- A homogeneous Poisson failure process is assumed; age/usage-dependent hazards and condition monitoring are not modeled.
- Ongoing repairs are right-censored; only completed repair episodes contribute to MTTR summaries.
- The continue/repair/replace model uses explicit analyst-provided post-action rates and cost inputs; no causal repair effect is inferred.
- Expected availability is an additive expected-downtime approximation, not a stochastic service guarantee.
- Reliability is not yet injected into event-simulation breakdowns or integrated-MILP asset-availability constraints.
- Technician capacity, spare parts, repair queues, replacement lead times, tax, financing and residual-value uncertainty remain out of scope.
