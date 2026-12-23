# MEPO 0.25.2 — Acceptance Criteria

## Required behavior

- [x] Accept two composite snapshots with distinct operational and inventory source `as_of` timestamps.
- [x] Reject a current cutoff that is not later than the previous cutoff.
- [x] Reject a component source timestamp later than its composite cutoff.
- [x] Measure component source age against the declared cutoff without silently changing source timestamps.
- [x] Compare assets by `asset_id`.
- [x] Compare inventory positions by `(item_type, item_id, location_id)`.
- [x] Compare purchase-order lines by `po_line_id`.
- [x] Compare shipment events by `shipment_id`, including expected-arrival changes.
- [x] Compare goods-receipt events by `receipt_id`, including accepted/rejected/inspection/posted disposition changes.
- [x] Ignore `state_age_hours`-only asset changes.
- [x] Normalize timezone-aware timestamps to UTC before field-level comparison.
- [x] Report missing rows without interpreting them as closure, deletion, retirement, receipt, or completion.
- [x] Preserve error severity when a newly added asset, inventory position, or purchase-order line contains a hard conflict.
- [x] Build all current planning quantities from the current snapshot only.
- [x] Keep 1P and independent-owner asset states separate.
- [x] Keep spare parts and equipment stock separate.
- [x] Keep open-to-ship balances, shipment in-transit quantities, accepted-not-posted quantities, and inspection holds separate.
- [x] Never add receipts or pipeline quantities to the current on-hand balance.
- [x] Fingerprint recommendation action, target, item, location, supplier, quantity, planning window, and policy-context hash.
- [x] Distinguish within-run duplicates, cross-run reissues, and reissues after execution.
- [x] Require all current recommendation records in one comparison to share one `originating_run_id`.
- [x] Reject Boolean values for freshness thresholds before numeric coercion.
- [x] Expose explicit `readiness_reasons` in the re-rooted planning input and surface those reasons in top-level diagnostics.
- [x] Serialize composite inventory identity keys as canonical JSON arrays.
- [x] Report legacy planner compatibility blockers; do not auto-convert incomplete data to 0.24 planner records.
- [x] Produce deterministic ordering and input hashes.
- [x] Provide CLI, schemas, docs, and synthetic paired input.
- [x] No operational side effects.

## Verification

```bash
python examples/operations/build_synthetic_rolling_horizon_input.py
python examples/operations/run_rolling_horizon.py \
  --input data/synthetic/rolling_horizon/rolling_horizon_input_0_25_2.json \
  --output outputs/0.25.2/rolling_horizon_result.json
python examples/operations/run_rolling_horizon.py --write-schemas
python -m pytest -q tests/test_rolling_horizon.py
python -m pytest -q
git diff --check
```

The synthetic run should report the rental status transition, inventory position changes, purchase-order line changes, shipment ETA change, goods-receipt addition, 8 open-to-ship filter units, 4 in-transit filter units, 1 inspection-hold unit, a duplicate recommendation warning, a visible readiness reason for the confirmed rental overlapping the current cutoff, and a blocked legacy-planner adapter assessment.
