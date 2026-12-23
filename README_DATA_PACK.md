# MEPO — Data, Schema, and Analyst Template Pack

This index describes the current data and schema catalogue through MEPO 0.25.0.

## Catalogue

- **65 CSV templates** across estimation, simulation, asset transfer, fleet operations, reliability, maintenance, and spare-parts planning.
- **13 JSON input and metadata templates** for analyst-prepared scenarios.
- **145 JSON Schemas** covering the published input and result contracts.
- Synthetic examples and reproducible outputs for estimation, sourcing, integrated operations, reliability, spare-parts planning, and operational-state reconciliation.

The full catalogue is under `data/templates/`; machine-readable contracts are under `schemas/`. `MANIFEST.sha256` fingerprints the current source and documentation files and excludes itself.

## Operational data versus model scenarios

Raw operational history (requests, rentals, listing exposures, asset identity, owner offers, transfer events, service cases, costs, and receipts) must come from actual source systems and be de-identified before it enters the research workflow. Analyst-prepared scenarios (demand by period, purchase candidates, route matrices, supplier options, maintenance plans, and scenario probabilities) are model assumptions, not raw observations. Every assumption must have an explicit source note and provenance classification.

Do not commit names, phone numbers, national IDs, medical records, precise home addresses, bank credentials, or other direct identifiers. Keep approved de-identified extracts in the local, ignored real-data workspace.

## Current operational-state inputs

MEPO 0.25 adds `data/synthetic/operational_state/snapshot_0_25.json` as a synthetic example of the `OperationalStateSnapshot` contract. The input combines one row per physical asset with optional listings, rentals, and externally observed outsourced-repair service cases. The corresponding schemas are:

- `schemas/operational_state_snapshot.schema.json`
- `schemas/operational_state_reconciliation_result.schema.json`

Multiple listings may reference one physical asset; they do not multiply stock. Repair-provider stages and costs are observations, not MEPO-controlled decisions. An asset remains blocked until its operational condition and release status are explicitly refreshed.

## Spare-parts planning boundary

The 0.22–0.24 spare-parts modules remain analytical planning components. They do not execute purchase orders or connect to live inventory. Their use in the core operating workflow requires explicit platform authority over part procurement. When the contractor supplies parts, their availability and delay are external service observations.

## Synthetic evidence rule

Synthetic examples validate data contracts, model mechanics, and software invariants only. They are not evidence of real demand, contractor reliability, supplier performance, asset availability, profitability, or investment attractiveness.

## Ownership

**Maintainer:** `ThinkOutSideTheBlock`. The maintainer is responsible for review, evidence, and release decisions.
