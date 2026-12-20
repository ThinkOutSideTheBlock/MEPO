# MEPO Simulation Package

MEPO 0.9 provides a discrete-event operations simulator for analyst-prepared scenarios.

Main public functions:

```python
from mepo.simulation import EventSimulationConfig, run_simulation, compare_policies
```

- `EventSimulationConfig`: validates a stationary arrival process, fixed Listing alternatives, physical capacity, owner reliability, rental duration and cost assumptions.
- `run_simulation`: runs independent seeded replications and returns replication-level plus aggregate KPIs.
- `compare_policies`: compares two or more policies under common segment arrival streams and stable request-level random marks.

The simulator is not a production booking, owner-contact, payment or dispatch workflow. It does not choose purchase quantities, infer causal effects, or automatically estimate all inputs from raw historical files. Use the 0.4–0.6 empirical modules to prepare documented parameter estimates; use the 0.7–0.8 models for asset acquisition and robust sourcing economics.

See `docs/MEPO_0.9_EVENT_SIMULATION.md` for the event semantics, calibration mapping, output definitions and limitations. Templates under `data/templates/simulation/` are analyst-facing model configuration templates, not raw event collection forms.
