# MEPO 0.12 Data Collection Pack

This pack includes all current data templates, JSON Schemas, historical handoff guides and synthetic 0.12 scenario fixtures. It does not contain real customer or patient records.

Start with `README_FA.md` and the P0 instructions in `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`. For transfer-history semantics, see `docs/MEPO_0.12_TEAM_DATA_HANDOFF_FA.md`.

Distinguish observations from analyst-prepared assumptions:

- `asset_transfer_events_template.csv` is for actual historical transfer events.
- `transfer_lanes_template.csv`, `asset_initial_locations_template.csv` and `scheduled_asset_transfers_template.csv` are event-simulation scenario inputs.
- `geographic_rebalancing_scenario_template.json` is an analyst-built MILP scenario for one equipment category per solve.

The `MANIFEST.sha256` file records the SHA-256 digest of every other file in this pack.
