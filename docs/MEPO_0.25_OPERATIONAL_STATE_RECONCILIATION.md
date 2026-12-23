# MEPO 0.25 — Asset Operational State Reconciliation

## 1. Purpose

MEPO 0.25 adds a snapshot-based state reconciler for physical assets exposed through one or more marketplace listings. It reconciles asset condition, active listings, rental commitments, and externally observed outsourced-repair service cases into one operational state per physical asset.

The reconciler is the first vertical slice of the 0.25 state-reconciliation milestone. It does not yet reconcile warehouse stock, open purchase orders, or live vehicle status; those are separate 0.25 follow-on increments. It does not connect to a live ERP, create bookings, execute procurement, dispatch vehicles, select repair contractors, schedule technicians, or control repair work.

## 2. Control boundary

The platform may make decisions about its own asset purchases, capacity, listing policy, inventory positioning, and logistics planning. Under the current operating model, repair work is outsourced. The contractor controls acceptance, queue position, repair execution, technician assignment, and repair quality. MEPO records observed contractor milestones and costs as external data.

A returned device is not automatically available. It remains `awaiting_release` until a later snapshot records an explicit release status and the asset's operational condition is independently updated. A closed service case does not imply a serviceable device.

## 3. Inputs

The `OperationalStateSnapshot` contract contains:

- `assets`: exactly one current record per physical `asset_id`, including category, supply channel, owner (for independent supply), zone, operational condition, and the time that condition was last verified;
- `listings`: zero or more listing records linked to physical assets; multiple listings may reference the same asset;
- `rentals`: rental status and timezone-aware interval, linked to both listing and physical asset;
- `outsourced_repair_cases`: current contractor/service-case stage, contractor reference, reported milestones, and observed quote/actual cost fields.

All operational timestamps must include an explicit UTC offset. The snapshot `as_of` timestamp is the cut-off at which the state is reconstructed. Asset-state updates and repair-case milestones may not be later than `as_of`.

The scenario is validated for unique identifiers and referential integrity. A rental's `asset_id` must match the asset referenced by its listing. An independent-owner listing must carry the same `owner_id` as its physical asset. A platform-owned listing must not declare an independent owner.

## 4. Effective asset states

| State | Meaning | Available for a new rental at `as_of` |
|---|---|---:|
| `available` | Serviceable asset with no current rental, current reservation, or open repair block. | Yes |
| `reserved` | A confirmed rental interval currently overlaps `as_of`. | No |
| `rented` | An active rental references the asset. | No |
| `failed` | The asset is marked failed and is not currently rented or in an open repair case. | No |
| `external_service` | An open outsourced-repair case has not reached returned-pending-release status. | No |
| `awaiting_release` | The device has been returned, but external operational release is not confirmed. | No |
| `retired` | The asset is retired. | No |
| `unknown` | The source marks condition unknown, or a declared freshness threshold is exceeded. | No |
| `data_conflict` | Conflicting commitments or evidence require manual reconciliation. | No |

Future confirmed rentals are reported separately and do not alter current `as_of` availability. A future planning model must apply the actual rental intervals when evaluating a proposed rental period.

## 5. Conflict handling

The reconciler does not guess when evidence conflicts. It marks the asset `data_conflict` and emits diagnostics for conditions including:

- more than one active rental for a single physical asset;
- more than one current confirmed reservation for one physical asset;
- simultaneous active rental and outsourced repair;
- multiple non-terminal service cases for one physical asset;
- active rental status outside the declared rental interval;
- current reservation on an asset marked failed;
- retired asset with a current or future operational commitment.

An active rental whose asset condition is marked failed remains visible as `rented`, with an explicit warning. This preserves the customer commitment and the failure signal without converting the state into an available unit.

## 6. Freshness

`max_asset_state_age_hours` is an optional analyst-declared threshold. When supplied, a stale asset record whose condition is otherwise serviceable is marked `unknown` and blocked from availability. When omitted, no freshness rule is applied. The model never silently assumes a 24-hour or other freshness threshold.

## 7. Outputs

The result includes one row per physical asset, status counts, available and marketplace-exposed asset counts, current and future rental identifiers, active listing identifiers, open service-case identifiers, contractor references, diagnostic messages, a declared input hash, and limitations.

`available_for_new_rental` describes the reconciled state at the snapshot's `as_of` timestamp only. It is not a guarantee of availability for an arbitrary future interval and does not override listing-level customer choice.

## 8. Reproducibility

Example:

```bash
python -m examples.operations.run_state_reconciliation \
  --input data/synthetic/operational_state/snapshot_0_25.json \
  --output outputs/operational_state_reconciliation_0_25/result.json \
  --max-asset-state-age-hours 24
```

The command writes a JSON result and prints status counts, available asset count, diagnostic count, and the SHA-256 input hash. The supplied example is synthetic and validates software behaviour only.

## 9. Limitations

- This release reconciles one supplied snapshot. It does not ingest live APIs, ERP feeds, or event streams.
- Warehouse stock, equipment/spare-part open purchase orders, and vehicle availability are not yet part of this first 0.25.0 slice.
- It does not perform an external state refresh or trigger rolling-horizon optimization.
- It does not select, rank, negotiate with, or schedule contractors.
- Contractor service milestones, prices, and quality are observations, not decision variables.
- It does not infer a repair success from `released`; asset condition must be refreshed from an authoritative inspection or operational source.
- It does not infer causal contractor performance or predict repair duration.
- Future reservations are reported, not optimized against proposed future rental intervals.
- It does not infer clinical suitability or certify a medical device.
