# MEPO estimation data templates

Use the canonical CSV headers exactly as supplied. The matching JSON Schemas are in `schemas/estimation/`. Field meaning, units, row grain, priority and privacy rules are documented in `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`.

Start with the P0 files: demand requests, rental episodes, asset registry, financial transactions, cost events, supplier contracts, and segment-month coverage. Submit optional P1/P2 tables only when the source records actually exist.

Do not put names, phone numbers, exact home addresses, national IDs or clinical information into these files. Do not invent missing observations; report coverage gaps in the metadata. If a cost event is also present in the settlement ledger, use `financial_transaction_id` to link the two records and avoid double-counting later.

Financial transaction rows must populate `transaction_role` (`cash_movement`, `settlement_allocation`, `revenue_recognition`, `cost_recognition`, or `adjustment`). Do not represent a commission allocation as an additional cash inflow if it is already retained from a gross customer receipt. The role records source semantics; it does not automatically make an IFRS/GAAP principal-agent judgment.

For a Persian field-by-field handoff to the data collection team, see `docs/MEPO_0.4_TEAM_DATA_HANDOFF_FA.md`.
