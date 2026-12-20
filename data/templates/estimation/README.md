# MEPO estimation data templates

Use the canonical CSV headers exactly as supplied. The matching JSON Schemas are in `schemas/estimation/`. Field meaning, units, row grain, priority and privacy rules are documented in `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`.

Start with the P0 files: demand requests, rental episodes, asset registry, financial transactions, cost events, supplier contracts, and segment-month coverage. Submit optional P1/P2 tables only when the source records actually exist.

Do not put names, phone numbers, exact home addresses, national IDs or clinical information into these files. Do not invent missing observations; report coverage gaps in the metadata. If a cost event is also present in the settlement ledger, use `financial_transaction_id` to link the two records and avoid double-counting later.

Financial transaction rows must populate `transaction_role` (`cash_movement`, `settlement_allocation`, `revenue_recognition`, `cost_recognition`, or `adjustment`). Do not represent a commission allocation as an additional cash inflow if it is already retained from a gross customer receipt. The role records source semantics; it does not automatically make an IFRS/GAAP principal-agent judgment.

For `listing_exposures.csv`, the current MEPO 0.5 contract requires an explicit `decision_resolution` value (`selected`, `no_purchase`, `pending`, or `unknown`) repeated across every row in the choice set. Never infer `no_purchase` from missing follow-up. Link `request_id` where possible. See `docs/MEPO_0.5_CHOICE_ESTIMATION.md` and the Persian field-by-field handoff `docs/MEPO_0.4_TEAM_DATA_HANDOFF_FA.md`.

For `supplier_offer_events.csv`, use `supplier_offer_events_template.csv`. One row is one offer actually sent to one independent owner. Record response and fulfillment as two different stages; do not code a customer/platform cancellation as an owner failure, and do not code a still-open offer as a timeout. See `docs/MEPO_0.6_SUPPLIER_RELIABILITY.md` and `docs/MEPO_0.6_TEAM_DATA_HANDOFF_FA.md`.

For `asset_transfer_events.csv`, use `asset_transfer_events_template.csv`. One row is one historical/recorded asset-transfer event. Populate `equipment_category` when the source or a verified asset registry crosswalk can establish it; unknown categories are reported separately and never pooled with known categories. Keep the physical `asset_id` stable across Listings and transfer rows. Completed movements require actual departure and arrival timestamps; if actual cost is supplied, include its cost-record reference. Do not invent distance, cost, origin, destination or timestamps. These are historical observations, unlike the lane and scheduled-transfer templates under `data/templates/simulation/`, which are scenario inputs. See `docs/MEPO_0.12_TEAM_DATA_HANDOFF_FA.md`.

For descriptive lane summaries, run `python -m examples.estimation.calibrate_transfer_lanes --input /path/to/asset_transfer_events.csv --output-dir /path/to/lane-calibration --provenance observed --provenance-note "Source window and extraction method"`. The report provides median and P90 values and SHA-256 input provenance. It is not a forecast or automatic route recommendation.
