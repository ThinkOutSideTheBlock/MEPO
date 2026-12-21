# MEPO 0.14 — Data, Schema and Analyst Template Pack

This pack preserves the prior MEPO data contracts and adds the 0.14 integrated multi-period operations scenario templates.

## Included content

- `data/templates/` — all current data templates across estimation, portfolio, sourcing, rebalancing, simulation, vehicle routing and integrated operations.
- `schemas/` — all published JSON Schemas, including the 12 integrated-operations schemas.
- `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md` — foundational collection rules and privacy constraints.
- `docs/MEPO_0.11_EMPIRICAL_SIMULATION_CALIBRATION.md` — empirical arrivals and rental duration calibration.
- `docs/MEPO_0.12_GEOGRAPHIC_REBALANCING.md` — aggregate geographic rebalancing.
- `docs/MEPO_0.13_ASSET_LEVEL_VEHICLE_ROUTING.md` — physical asset selection and vehicle routing.
- `docs/MEPO_0.14_INTEGRATED_MULTI_PERIOD_OPERATIONS.md` — integrated purchase, service, inventory and route optimization.
- `docs/MEPO_0.14_TEAM_DATA_HANDOFF_FA.md` — Persian team/analyst handoff.
- `docs/MEPO_0.14_ACCEPTANCE_CRITERIA.md` — acceptance checks.
- `docs/MEPO_0.14_TEST_RESULTS.md` — verification results.
- `data/synthetic/integrated/` — labelled synthetic two-zone example only.

## Important distinction

Raw operational history (requests, rentals, asset identity, owner offers, transfers, finance and cost events) should be recorded from actual source systems and de-identified before entering MEPO. Files under `integrated_operations/` are analyst-prepared scenario inputs, not operational data-entry forms. Purchase candidates, demand by period, lane costs, road matrices, fleet economics, unmet-demand penalties and `platform_net_contribution_per_rental_toman` must be evidence-backed or explicitly labelled synthetic/assumed. The per-rental contribution is mandatory for every physical asset and purchase candidate; it represents platform-retained rental economics after direct variable costs, excluding purchase capex and separately modelled vehicle/lane transfer costs. Do not equate GMV or owner pass-through remittance with platform revenue, and do not replace an unknown contribution with zero.

Do not put names, phone numbers, national IDs, medical records, precise home addresses, bank credentials or other direct identifiers in this research pack.

`MANIFEST.sha256` contains SHA-256 fingerprints for the packed files. It excludes itself.
