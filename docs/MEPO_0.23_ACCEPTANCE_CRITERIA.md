# MEPO 0.23 — Acceptance Criteria

- [ ] Scenario probabilities are positive and sum to one.
- [ ] Regular order quantities are a single common first-stage decision, not duplicated by scenario.
- [ ] Regular supplier daily capacity is shared across all part/location options for that supplier.
- [ ] Supplier shocks are keyed by supplier and order day and validated against regular supplier IDs.
- [ ] `on_time`, `delayed` and `failed` delivery outcomes produce correct scenario-specific receipts.
- [ ] Regular procurement cost remains paid when a scenario records a failed delivery.
- [ ] Emergency orders are scenario-specific and share supplier/day capacity across part/location options.
- [ ] Emergency arrivals respect declared lead times and do not arrive outside the horizon.
- [ ] Inventory balance reconciles opening stock, regular receipts, emergency receipts, planned/corrective demand, unmet demand and closing stock.
- [ ] Inventory never becomes negative.
- [ ] Planned-maintenance part requirements map to tasks scheduled in the fixed preventive plan and are consumed on selected day.
- [ ] Corrective and planned-maintenance shortages are separately represented and penalized.
- [ ] Safety-stock shortfall is explicit, bounded and penalized.
- [ ] CVaR is reported for risk-neutral and risk-averse runs; it enters the objective only when lambda is positive.
- [ ] Objective reconciles fixed maintenance-plan cost + first-stage regular procurement + expected recourse + lambda × CVaR.
- [ ] No unlisted emergency supplier is invented when no emergency option exists.
- [ ] Output contracts validate against published JSON Schemas.
- [ ] CLI JSON input round-trip and all CSV exports pass.
- [ ] Previous 0.22 deterministic spare-planning tests remain green.
- [ ] Synthetic inputs and outputs are labelled and are not described as empirical marketplace evidence.
- [ ] Manifest, source archive, Git Bundle and clean working tree are verified.

## Optimality boundary

An `optimal` result is scoped to the finite scenario set, declared supplier options, integer ordering/inventory variables and the stated two-stage perfect-information recourse assumptions. It is not a global optimum for the real marketplace, nor a multistage policy with gradual information arrival.
