# MEPO — Medical Equipment Marketplace Optimization Framework

**MEPO** is a modular analytical research kernel and decision laboratory for a listing-based medical-equipment rental marketplace. It combines empirical estimation, economic evaluation, mathematical optimization, and discrete-event simulation to support decisions about owned equipment, independent-owner capacity, inventory, and logistics.

**Current development target:** `0.25.0` — Asset Operational State Reconciliation
**Last validated release:** `0.24.0`
**Repository owner:** [ThinkOutSideTheBlock](https://github.com/ThinkOutSideTheBlock)

MEPO is not a customer-facing marketplace, booking backend, payment service, supplier portal, ERP, live dispatch application, or clinical system.

## Business model and control boundaries

- **Platform-owned supply (1P):** the platform owns the physical asset and controls its rental rate.
- **Independent supply (3P):** the independent owner controls the asking rental price; the platform earns a commission.
- Customers select a specific listing. MEPO must not silently substitute another listing or physical asset.
- Multiple listings may reference one physical asset. A listing is not an additional unit of inventory.
- The platform analytically plans its own inventory and logistics. It does not execute bookings, payments, or dispatches.
- Repairs are outsourced. Contractor acceptance, repair queues, repair duration, repair quality, and technician scheduling are external observations, not MEPO decision variables. A returned device remains blocked until an externally verified release update is recorded.
- Safety, technical compatibility, and device release requirements are hard constraints. They are never traded against revenue or utilization.

See [Project Mission](docs/governance/PROJECT_MISSION.md) and [ADR-0002: Outsourced Repair Boundary](docs/decisions/ADR-0002-outsourced-repair-boundary.md).

## Capability map

| Area | Implemented capability |
|---|---|
| Portfolio economics | Deterministic owned-asset portfolio sizing and management NPV under supplied demand and channel assumptions. |
| Empirical estimation | Descriptive demand, rental-duration, listing-choice, owner-offer response, fulfillment, and transfer-lane estimation. |
| Sourcing | Two-stage stochastic sourcing and interval distributionally robust policy comparison. |
| Simulation | Discrete-event rental operations, shared physical assets, time-varying demand, and reliability-aware asset downtime. |
| Geographic operations | Multi-zone rebalancing, physical asset transfer, heterogeneous shared fleets, and bounded multi-trip scheduling. |
| Lifecycle and reliability | Asset lifecycle economics, repairable-asset reliability estimates, and decision analysis with analyst-supplied assumptions. |
| Spare-parts research | Deterministic, two-stage, and multistage scenario-tree spare-parts planning. These are analytical modules; procurement and repair execution remain external. |
| Operational state (0.25) | Reconciles asset, listing, rental, and outsourced-repair snapshots; detects conflicts; reports current availability without controlling contractors. |

## MEPO 0.25 — Asset Operational State Reconciliation

The 0.25 development target adds a snapshot-based reconciliation layer. It consumes one physical-asset record per asset, optional listing records, rental status records, and externally observed repair-service cases.

It reports one effective state per physical asset, including `available`, `reserved`, `rented`, `failed`, `external_service`, `awaiting_release`, `retired`, `unknown`, or `data_conflict`. It also reports active listings, rental commitments, future reservations, open service cases, contractor references, data-quality diagnostics, and a deterministic input hash.

The reconciler does not choose contractors, schedule repairs, assign technicians, infer a successful repair from a closed service case, execute purchase orders, or connect to a live ERP. A freshness threshold is optional and explicit; it is not silently assumed.

Run the synthetic example:

```bash
python -m examples.operations.run_state_reconciliation \
  --input data/synthetic/operational_state/snapshot_0_25.json \
  --output outputs/operational_state_reconciliation_0_25/result.json \
  --max-asset-state-age-hours 24
```

Input and output contracts are published in:

- `schemas/operational_state_snapshot.schema.json`
- `schemas/operational_state_reconciliation_result.schema.json`

The full specification is in `docs/MEPO_0.25_OPERATIONAL_STATE_RECONCILIATION.md`.

## Installation and tests

Python `3.11` or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -c constraints.txt -e '.[test]'
python -m pytest -q
```

Run the 0.25 module tests only:

```bash
python -m pytest -q tests/test_operational_state_reconciliation.py
```

## Repository structure

```text
mepo/                 Reusable estimation, economics, operations, and simulation modules
examples/             Reproducible command-line examples
schemas/              JSON Schema contracts
data/
  synthetic/          Synthetic software-validation fixtures
  templates/          Blank analyst input templates
docs/                 Specifications, governance, and architecture decisions
tests/                Unit, integration, edge-case, and regression tests
outputs/              Reproducible example outputs
experiments/           Local experiments; sensitive raw data must not be committed
```

## Evidence and interpretation rules

Synthetic inputs and outputs validate software mechanics only. They are not evidence of real demand, customer behaviour, supplier performance, repair turnaround, profitability, or investment attractiveness. Estimators are descriptive unless a design explicitly identifies a causal effect. Optimization results are conditional on their supplied data, assumptions, and declared feasible region.

Every release must distinguish observed facts, estimates, analyst assumptions, model recommendations, and decisions requiring human approval. See [Research Workflow](docs/governance/RESEARCH_WORKFLOW.md), [Repository Structure](docs/governance/REPOSITORY_STRUCTURE.md), [Roadmap](docs/governance/ROADMAP.md), and [CHANGELOG](CHANGELOG.md).

## Data handling

Do not commit identifiable customer, patient, or owner data. Use approved de-identified extracts and preserve source provenance locally. Distribution and reuse terms have not been declared in this repository.
