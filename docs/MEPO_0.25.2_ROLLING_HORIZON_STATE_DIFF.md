# MEPO 0.25.2 — Rolling-Horizon State Diff and Re-rooting

## Purpose

MEPO 0.25.2 compares two declared operational/inventory snapshots, reports material changes, checks externally supplied recommendation records for duplicate action fingerprints, and constructs a re-rooted planning input from the current snapshot.

This increment is a deterministic state-management layer. It does not generate decisions and does not execute bookings, payments, stock adjustments, purchase orders, dispatches, contractor assignments, or repair work.

## Input contract

A `RollingHorizonStateDiffInput` contains:

- `previous`: a `RollingHorizonSnapshot` with an operational snapshot, an inventory/procurement snapshot, a planning cutoff, and optional freshness thresholds;
- `current`: the corresponding later snapshot;
- `previous_recommendations` and `current_recommendations`: optional recommendation records emitted by an external planning process.

`current.cutoff_at` must be later than `previous.cutoff_at`. Each component source has its own `as_of` timestamp. Component timestamps may differ, but neither may be later than its composite cutoff. A declared `max_component_age_hours` makes stale component feeds explicit; source timestamps are never silently overwritten or aligned. Freshness is reported for both previous and current component snapshots, while current-snapshot freshness controls the re-rooted planning-readiness status.

## State identities and diff rules

| Entity | Stable identity | Material comparison |
|---|---|---|
| Physical asset | `asset_id` | All reconciled state fields except `state_age_hours` |
| Inventory position | `(item_type, item_id, location_id)` | All reconciled position fields |
| Purchase-order line | `po_line_id` | All reconciled line-state fields |
| Shipment event | `shipment_id` | All shipment fields, including expected arrival |
| Goods-receipt event | `receipt_id` | All receipt quantities and disposition fields |

An elapsed increase in `state_age_hours` alone is not a material state change. A missing row is emitted as `missing_from_current_snapshot`; it is not interpreted as retired, deleted, closed, received, or completed. Added rows are reported without inferring why they appeared.

Timestamp values are normalized to UTC before field-level comparison. Equivalent instants expressed with different UTC offsets therefore do not create false changes. Composite inventory identity keys are serialized as compact JSON arrays so downstream consumers do not need to parse Python tuple notation. Hard conflicts retain `error` severity even when the affected entity is first observed in the current snapshot.

The current reconciled snapshot is authoritative for the re-rooted planning input. Previous quantities are used only to calculate deltas and recommendation history. Quantities are never added across snapshots.

## Re-rooted planning input

The output carries:

- platform-owned, independent-owner, and other-channel asset states separately;
- the current reconciled inventory positions, with spare parts and unregistered equipment stock separated;
- current purchase-order line states;
- unshipped open purchase-order balances;
- shipment-level in-transit balances with their own expected arrival timestamps;
- received-but-not-posted accepted quantities and inspection-hold quantities.

These supply pipeline categories remain separate. No open PO or in-transit quantity is added to on-hand inventory. Accepted receipts already posted to the inventory source are not added a second time. Re-rooted planning readiness is `blocked` on hard source conflicts, `degraded` on material freshness/ambiguity issues or missing current entities, and otherwise `ready`. The re-rooted input exposes `readiness_reasons` with the specific source diagnostic, entity, and message behind that status. These reasons are also surfaced in the top-level result diagnostics.

## Recommendation duplicate detection

`RecommendationRecord.fingerprint()` hashes:

- action type and target entity;
- item type, item, location, and supplier;
- quantity;
- effective planning-window start and end;
- policy-context hash.

The fingerprint excludes recommendation ID, originating run ID, source note, and lifecycle status. This allows different IDs from different runs to be recognized as the same action under the same policy context.

All records in `current_recommendations` must belong to one `originating_run_id`. This keeps the `duplicate_within_current_run` classification semantically precise; the previous recommendation collection may contain records from multiple historical runs.

The registry reports three cases:

- `duplicate_within_current_run`: multiple active records in the current input have the same fingerprint;
- `duplicate_across_runs`: a previously active fingerprint reappears in the current input under a different recommendation ID;
- `reissued_after_execution`: a current active record matches a prior record marked executed.

Rejected, superseded, and expired recommendations do not suppress a new proposal. Matching is diagnostic only; no recommendation is automatically suppressed or acted upon.

Freshness thresholds reject Boolean values before Pydantic numeric coercion; `true` and `false` are not interpreted as numeric hour thresholds.

## Legacy multistage spare planner compatibility

The output includes an explicit compatibility assessment for `MultistageSparePlanningScenario` from 0.24. It intentionally does not instantiate the legacy model.

The current 0.25.1 state contract does not carry the 0.24 planner's required spare-stock safety-stock and holding-cost inputs, reservation quantities in the planner's stock contract, supplier cost/capacity options, scenario tree, demand inputs, or regular/emergency PO classification. The 0.25.1 procurement result also aggregates multiple shipment and receipt events at the PO-line level. These cannot be safely collapsed into the 0.24 planner's single quantity/single arrival-day existing-order model.

Any future adapter must receive and validate those missing policy/economic inputs, preserve shipment and receipt cohorts, and reject ambiguous order types or inventory reservations. It must not infer them from supplier names, current dates, or aggregate quantities.

## CLI

Build the paired synthetic input:

```bash
python examples/operations/build_synthetic_rolling_horizon_input.py
```

Run the comparison:

```bash
python examples/operations/run_rolling_horizon.py \
  --input data/synthetic/rolling_horizon/rolling_horizon_input_0_25_2.json \
  --output outputs/0.25.2/rolling_horizon_result.json
```

Generate Draft 2020-12 schemas:

```bash
python examples/operations/run_rolling_horizon.py --write-schemas
```

## Synthetic example expected facts

The paired fixture represents a one-day transition:

- the confirmed rental on `OXY-004` moves from a future reservation to a current reservation at the new cutoff;
- the filter balance moves from 7 to 12 after a synthetic accepted receipt of 5 units is posted;
- 8 filter units remain open to ship;
- 4 of the 10 shipped filter units remain in transit;
- 1 received filter unit remains on inspection hold;
- the filter position remains `serviceable=10`, `reserved=3`, and `available_to_allocate=7` in the current snapshot;
- the duplicate synthetic filter-purchase recommendation is flagged by its action fingerprint;
- the shipment's expected-arrival change is independently reported by `shipment_id`;
- the newly observed goods receipt is independently reported by `receipt_id`;
- the confirmed-rental overlap appears as an explicit readiness reason in the re-rooted input and top-level diagnostics;
- the legacy multistage planner compatibility status remains blocked.

The synthetic values validate software behavior only; they are not observed market or operational performance.
