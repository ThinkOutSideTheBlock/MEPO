# MEPO 0.22 — Acceptance Criteria

## Condition assessment

- [x] Condition observations use timezone-aware timestamps and a normalized 0=healthy, 1=critical index.
- [x] Duplicate observation IDs, unknown assets and future observations are rejected.
- [x] Missing or stale observations yield `unknown` with no adjusted failure rate.
- [x] Warning, maintenance-due and critical thresholds are ordered and validated.
- [x] The hazard multiplier is explicit and analyst-calibrated; no causal maintenance effect is inferred.
- [x] Trend and days-to-critical are emitted only as diagnostics, with limitations.
- [x] Strict adapter refuses tasks without fresh condition evidence; explicit baseline fallback is recorded.
- [x] Per-asset reliability rates and baseline Poisson interval endpoints can be transformed for the existing simulation adapter; pooled group estimates remain flagged as unadjusted.

## Spare-aware maintenance MILP

- [x] Every maintenance task selects one feasible task/day/team candidate or optional defer candidate.
- [x] Team skill-hour capacity is shared by team and day across equipment categories.
- [x] Part requirements reference known task IDs and matching part/location inventory records.
- [x] Supplier options reference matching inventory records.
- [x] Purchase quantities and order activations are integer/binary and satisfy min/max order quantities.
- [x] Supplier daily capacity is shared across that supplier's part/location options.
- [x] Supplier lead-time arrivals enter stock at start of arrival day.
- [x] Maintenance consumes required parts on selected day.
- [x] End-of-day stock is conserved and remains at/above safety stock.
- [x] Total objective reconciles to maintenance candidate cost + discounted procurement + discounted holding cost.
- [x] Inventory projection reconciles opening + receipts − consumption = closing.
- [x] Missing parts or lead times beyond the horizon can make mandatory work infeasible; no supply is invented.

## Reproducibility and outputs

- [x] Condition and spare planner CLIs validate CSV rows against Pydantic contracts.
- [x] Condition CLI can write a condition-adjusted 0.21 preventive scenario.
- [x] Spare planner emits JSON plan, purchase-order CSV and daily inventory projection CSV.
- [x] Synthetic demo covers condition → maintenance → procurement → inventory balance.
- [x] JSON Schemas are exported and structurally validated.
- [x] Synthetic data is labelled and not treated as observed market evidence.

## Known scope limits

- Raw sensor normalization, condition-based learned RUL, causal intervention effects, stochastic corrective-part demand, uncertain supplier lead time/reliability, inter-location part transfers, expiry, technician routing and platform-only profit optimization are not included.
