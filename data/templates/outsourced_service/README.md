# Outsourced-service calibration data templates (MEPO 0.26)

Use the CSV headers exactly as supplied. The matching JSON Schemas are under `schemas/estimation/`.

## Row grain and links

- `outsourced_service_cases_template.csv`: one row per distinct outsourced-service case, with the observed lifecycle milestones for one physical asset.
- `outsourced_service_cost_events_template.csv`: one row per canonical cost event using the existing MEPO `CostEventRecord` contract.
- `outsourced_service_cost_links_template.csv`: one row per explicit service-case/cost-event allocation. A cost event can link to only one case because the canonical cost contract has no allocation-share field.
- `observation_metadata_template.json`: provenance, timezone, extraction and exclusive cohort window.

The service-case cohort is entered by `requested_at` within `[observation_start, observation_end_exclusive)`. The timestamp `observation_end_exclusive_at` is midnight at the exclusive end date in the declared IANA timezone. Actual milestones must be strictly before this cutoff; contractual SLA deadlines may extend beyond it.

## Time definitions

- Response: request to provider acceptance or rejection.
- Handover: provider acceptance to collection from the platform/customer.
- Outbound transit: collection to physical receipt by the contractor.
- Contractor queue: contractor receipt to repair start.
- Repair duration: repair start to repair completion.
- Contractor post-repair delay: repair completion to contractor dispatch back.
- Return transit: dispatch back to platform return.
- Release delay: returned to independently verified asset release.
- Contractor turnaround: contractor receipt to dispatch back.
- End-to-end unavailability: request to asset release.

Milestones are not inferred from case status alone. In particular, a returned asset is not considered released without `released_at`.

## Censoring, terminal events and rework

Open stages are right-censored at the dataset cutoff only after the case has entered that stage. A cancellation, contractor withdrawal, loss or write-off before stage completion is a competing event. A provider rejection is a completed response event for response-delay analysis but a competing event for end-to-end release analysis. Rework must reference a completed predecessor case on the same physical asset; repeated cases are not automatically rework.

## Costs

Link cost events rather than copying amounts into service cases. Only actual invoice/cash/accounting bases are eligible; estimates are excluded. The first implementation conservatively excludes all records sharing a repeated `financial_transaction_id` and records missing transaction IDs. `amount_toman` is reported as recorded: the generic cost contract does not define it as a unit rate or a line total, so `quantity` is not multiplied or divided. Transaction IDs cannot detect duplicate records that were assigned different IDs; reconcile source references before analysis.

## Privacy and evidence boundary

Do not include names, phone numbers, national IDs, exact home addresses, medical records or clinical information. Synthetic examples are software fixtures only, not evidence of contractor reliability, provider service quality, market prices or actual economics. Estimates are descriptive; they do not schedule or optimize contractor capacity, technician assignment, queues, or repair execution.
