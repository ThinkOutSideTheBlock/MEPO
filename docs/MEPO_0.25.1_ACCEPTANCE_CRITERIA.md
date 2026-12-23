# MEPO 0.25.1 — Acceptance Criteria

- [ ] Validate timezone-aware snapshot and source-event timestamps.
- [ ] Enforce unique inventory keys, reservation IDs, PO-line IDs, shipment IDs, and receipt IDs.
- [ ] Reject unknown foreign-key references between reservations, inventory, PO lines, shipments, and receipts.
- [ ] Reconcile book balance against physical condition counts without automatic adjustment.
- [ ] Count only active reservations against serviceable units.
- [ ] Detect reservations exceeding serviceable stock.
- [ ] Carry partial shipments and multiple goods receipts independently.
- [ ] Calculate open-to-ship and in-transit quantities without counting undelivered POs as stock.
- [ ] Detect over-shipped PO lines and receipts exceeding available shipment quantities.
- [ ] Report delayed and overdue open PO quantities and overdue in-transit shipments.
- [ ] Report accepted-but-not-posted receipt quantities without adding them to inventory.
- [ ] Produce deterministic input/configuration hashes and common run metadata.
- [ ] Validate published JSON Schemas against the Pydantic contracts and synthetic fixture.
- [ ] Pass targeted tests, CLI round trip, and the complete regression suite.
- [ ] Keep all repository content English-only.

Synthetic fixtures are software tests only and are not evidence of observed warehouse or supplier performance.
