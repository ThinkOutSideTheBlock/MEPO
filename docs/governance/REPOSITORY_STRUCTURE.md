# MEPO Repository Structure

```text
MEPO/
├── mepo/                     # reusable analytical model library
│   ├── core/                 # shared contracts, result metadata, utilities
│   ├── schemas/              # canonical input/output contracts
│   ├── economics/            # pricing, finance, lifecycle, portfolio models
│   ├── operations/           # inventory, routing, scheduling, maintenance
│   ├── estimation/            # demand, duration, choice, supplier response (future)
│   ├── game_theory/           # participation, incentives, market design (future)
│   ├── stochastic/            # stochastic/robust models (future)
│   └── simulation/            # discrete-event simulation (future)
├── examples/                  # small reproducible examples, no live services
├── tests/                     # unit, property, oracle, integration tests
├── schemas/                   # JSON Schemas for canonical data/results
├── config/                    # example configuration only
├── data/
│   ├── synthetic/             # reproducible synthetic fixtures
│   └── templates/             # blank real-data templates
├── experiments/
│   ├── real_data/{raw,processed}/
│   ├── synthetic/{baseline,stress}/
│   └── results/<run_id>/
├── docs/
│   ├── governance/             # mission, workflow, structure
│   ├── models/                 # model specifications
│   └── decisions/              # design decision records
├── reports/
│   ├── audits/
│   └── decision_memos/
├── notebooks/                  # exploratory analysis only
├── outputs/                   # published reproducible examples/reports
├── pyproject.toml
├── constraints.txt
├── README.md
└── CHANGELOG.md
```

The current 0.3.1 codebase is retained as the baseline. Future packages such as `estimation`, `game_theory`, `stochastic`, and `simulation` should be added only when a validated model is ready; empty folders are placeholders, not delivered capabilities.
