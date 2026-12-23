# MEPO 0.25.2 — Release Notes

**Release date:** 2026-12-23
**Package version:** 0.25.2
**Status:** Tagged as `v0.25.2` and pushed to `origin` on 2026-12-23. No GitHub Release page has been created.

## Summary

MEPO 0.25.2 adds rolling-horizon state comparison across consecutive
operational and inventory/procurement snapshots. It reports material changes,
detects repeated recommendations, and builds a re-rooted planning input from
the current reconciled state.

## Added capabilities

- Composite snapshot comparison with explicit source timestamps and freshness.
- Asset, inventory-position, purchase-order-line, shipment, and goods-receipt diffs.
- UTC-normalized timestamp comparisons and deterministic entity identities.
- Missing-record diagnostics without inferring deletion or completion.
- Recommendation fingerprints and within-run/cross-run duplicate detection.
- Explicit planning readiness reasons.
- Re-rooted planning input with separate stock, open-order, shipment, and receipt
  pipeline quantities.
- Legacy planner compatibility assessment without lossy automatic conversion.
- CLI, Draft 2020-12 JSON Schemas, synthetic paired input, and regression tests.

## Operational boundaries

This increment is snapshot-based and has no operational side effects.
It does not create or execute purchase orders, bookings, reservations,
stock adjustments, dispatches, or repair actions.

Independent-owner inventory remains separate from platform-controlled stock.
Equipment stock remains distinct from registered operational assets.
Receipts and in-transit shipments are not added again to current on-hand stock.

## Synthetic verification

- 27 rolling-horizon tests passed.
- 600 total project tests passed.
- Input and result JSON Schemas validated.
- Six material state changes across five entity types were reported.
- One duplicate recommendation was detected.
- Planning readiness was `degraded` with an explicit confirmed-rental reason.
- Legacy spare planner compatibility was `blocked` intentionally.

These results are based on synthetic inputs and verify software behavior,
not empirical market performance or real-world operational economics.

## Known integration limitation

The legacy 0.24 multistage spare planner is not automatically populated from
the new planning input. Missing scenario-tree, demand, supplier-economics,
safety-stock, holding-cost, reservation, order-type, and multi-arrival-cohort
semantics must be supplied or mapped by a future validated adapter.

## Release status

Package version 0.25.2 was merged into main in commit `93b8534`.
The feature commit is `804739a`. Annotated tag `v0.25.2` was pushed
to origin. No separate GitHub Release page or pull request was created.
