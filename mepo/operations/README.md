# MEPO Operations Models

Import model modules explicitly.

- `rebalancing.py`: aggregate single-equipment-category, multi-zone, multi-period integer asset-flow optimization.

The rebalancing model is not a vehicle-routing solver and does not assign physical asset IDs. Its outputs require a separate asset-level feasibility step before they can become a pre-scheduled transfer scenario for the event simulator.

- `integrated.py`: bounded multi-period MILP joining purchase candidates, physical asset flows, rental service starts, unmet demand and vehicle route columns. See `docs/MEPO_0.14_INTEGRATED_MULTI_PERIOD_OPERATIONS.md`.
- `integrated_ingestion.py`: strict analyst CSV/JSON assembly and source fingerprints for the integrated operations model.

The 0.14 optimizer's exactness is limited to its complete generated route-column universe, short daily-period horizon and deterministic assumptions. It is not a live dispatch system.
