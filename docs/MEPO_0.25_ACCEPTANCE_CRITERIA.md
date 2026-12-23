# MEPO 0.25 — Acceptance Criteria

## Contract and ingestion

- [x] Asset, listing, rental, and outsourced-repair snapshot contracts reject unknown fields.
- [x] Identifiers are unique within each entity type.
- [x] All operational timestamps require timezone-aware values.
- [x] Asset and service-case timestamps later than snapshot `as_of` are rejected.
- [x] Listing-to-asset, rental-to-listing/asset, and service-case-to-asset references are validated.
- [x] 1P/3P owner identity semantics are enforced.

## Reconciliation

- [x] One output state is produced per physical asset, not per listing.
- [x] Multiple active listings do not multiply physical inventory.
- [x] Active rentals, current reservations, future reservations, failed assets, retired assets, outsourced service, and release-pending assets are distinguished.
- [x] A returned device stays blocked until explicit release and refreshed asset condition.
- [x] Conflicting current commitments produce `data_conflict` and diagnostics.
- [x] Optional freshness thresholds are explicit; no freshness assumption is silently applied.
- [x] A closed repair case does not automatically make a failed asset serviceable.
- [x] Input hash is reproducible for identical validated input.

## CLI and artefacts

- [x] JSON CLI validates input and writes a JSON result.
- [x] Input and output Draft 2020-12 JSON Schemas are published.
- [x] Synthetic example executes and produces a reproducible status summary.
- [x] Documentation declares the external repair boundary and model limitations.

## Verification

- [x] New 0.25 module tests pass (**25 tests**).
- [x] Full repository regression passes in grouped runs (**550 tests across 39 modules**, under both `python -m pytest` and `pytest`).
- [x] Python compilation passes.
- [x] Both JSON Schemas pass structural validation.
- [x] Synthetic fixture passes input validation and CLI execution.

Passing tests validates code mechanics and declared constraints. It does not validate real asset data, contractor performance, repair costs, repair quality, or business economics.


## Explicit 0.25.0 boundary

This increment reconciles physical assets, listings, rentals, and outsourced-repair cases only. Warehouse inventory, equipment/spare-part open purchase orders, vehicle availability, and rolling-horizon plan diffs remain follow-on 0.25 increments.
