# MEPO 0.23 — Two-Stage Stochastic Spare Parts & Maintenance Recourse

## Purpose

MEPO 0.22 planned regular spare procurement, inventory and maintenance against a deterministic supply/demand path. Version 0.23 adds a finite-scenario two-stage stochastic MILP:

- **Stage 1 (common here-and-now decisions):** regular supplier orders by part, location and order day. These order quantities are the same in every uncertainty scenario.
- **Stage 2 (scenario recourse):** after one complete uncertainty scenario is revealed, the model chooses emergency orders, scenario-specific inventory balances, planned-maintenance spare shortages, corrective spare shortages and safety-stock shortfalls.

The purpose is to evaluate how a planned regular procurement policy performs under corrective demand and regular supplier delivery disruptions, and how much emergency procurement or shortage recourse is required.

## Mathematical structure

Let `s` index uncertainty scenarios with probability `p_s`; `i` index regular supplier/part/location options; `e` index emergency supplier options; and `t` index days.

### First-stage regular orders

- `q[i,t]`: integer regular order quantity.
- `y[i,t]`: binary order activation.

For each option:

\[
q_{it} \leq U_i y_{it}, \qquad q_{it} \geq L_i y_{it}.
\]

Daily capacity is shared across all part/location offers belonging to the same regular supplier:

\[
\sum_{i:\,supplier(i)=g} q_{it} \leq Cap_g.
\]

The first-stage order variables are single variables, not duplicated by scenario. A regular order's cost is paid even when a scenario reports a failed delivery; claims, refunds and cancellations are not modeled.

### Scenario recourse

For each scenario the model creates:

- emergency integer orders and activation binaries;
- end-of-day integer inventory;
- separate unmet-unit variables for planned-maintenance and corrective demand;
- a safety-stock shortfall variable.

Emergency supplier daily capacity is shared across that supplier's part/location options within each scenario.

Inventory conservation for part/location `(p,l)` on day `t` is:

\[
I_{splt}=I_{spl,t-1}+R^{regular}_{splt}+R^{emergency}_{splt}
-D^{planned}_{plt}+U^{planned}_{splt}
-D^{corrective}_{splt}+U^{corrective}_{splt}.
\]

Receipts arrive at the start of their arrival day. A regular supplier shock is keyed by `supplier_id` and `order_day_index`:

- no shock / `on_time`: nominal lead time;
- `delayed`: nominal lead time plus `delay_days`;
- `failed`: no receipt inside the modeled horizon.

Emergency orders are assumed dependable at their declared lead time. The model does not invent a backup supplier when no emergency option is supplied: unmet demand is represented explicitly and penalized.

### Objective and risk measure

The objective is:

\[
C_{fixed\ PM}+C_{regular}^{(1)}+\mathbb{E}[C_{recourse}]
+\lambda\,CVaR_{\alpha}(C_{recourse}).
\]

`C_fixed PM` is the supplied preventive-maintenance plan's fixed objective, if a plan is attached. The regular-order cost is common to all scenarios. Recourse costs include emergency procurement, inventory holding, planned/corrective shortage penalties and safety-stock shortfall penalties.

The CVaR is calculated on scenario recourse loss only. This reflects uncertainty in the second-stage costs; it does not place common first-stage costs in the tail distribution. CVaR is always reported as a diagnostic. It enters the optimization objective only when `risk_aversion_lambda > 0`.

## Input contracts

The primary input is a `StochasticSparePlanningScenario` JSON object. Existing 0.22 contracts are reused for:

- `SparePartInventory`;
- `SparePartSupplierOption` for regular procurement;
- `MaintenancePartRequirement`;
- optional fixed `PreventiveMaintenancePlan`.

New 0.23 contracts include:

- `SpareUncertaintyScenario` with a positive probability;
- `CorrectiveSpareDemand` by scenario/part/location/day;
- `SupplierDeliveryShock` by regular supplier/order day;
- `EmergencySpareSupplierOption`.

Scenario probabilities must sum to one. A planned part requirement must reference a task that is already `scheduled` in the supplied preventive plan, and its part demand is consumed on that selected day. The preventive plan is fixed first-stage input; this release does not re-optimize its task dates after a supplier/demand scenario is revealed.

## Run

Create a synthetic fixture:

```bash
python -m examples.economics.run_stochastic_spares_demo
```

Run a prepared JSON scenario:

```bash
python -m examples.economics.run_stochastic_spare_planner \
  --scenario path/to/stochastic_spare_planning_scenario.json \
  --output-dir outputs/stochastic_spares
```

Outputs:

- `stochastic_spare_planning_result.json`;
- `first_stage_regular_orders.csv`;
- `scenario_recourse_summary.csv`;
- `scenario_inventory_projection.csv`;
- `scenario_unmet_spares.csv`;
- `scenario_emergency_orders.csv`.

## Important limitations

1. **Two-stage perfect-information recourse:** the complete uncertainty scenario is revealed before any recourse decision. Daily decisions inside a scenario do not satisfy a separate multistage non-anticipativity structure. Therefore this is not a rolling-horizon operational policy.
2. **Common first-stage regular plan:** all regular orders across the modeled horizon are treated as here-and-now decisions. The model does not progressively release the regular order plan day by day.
3. **Emergency supplier reliability:** emergency sources are assumed to deliver at their declared lead time. Emergency disruptions, partial fills and emergency-supplier capacity uncertainty are not modeled.
4. **Regular failed orders:** regular purchase cost is still paid for failed orders; refunds, cancellation and supplier claims are outside scope.
5. **No inter-location part transfers:** spare parts cannot be rebalanced between depots in this release.
6. **Fixed maintenance dates:** a supplied preventive plan is not rescheduled after scenario revelation.
7. **Scenario inputs are analyst assumptions:** scenario probabilities, delivery shocks, corrective demand, emergency supplier options and shortage penalties are not estimated automatically from the market.
8. **No component-specific uncertainty inference:** this release does not infer failure probability, supplier reliability or demand distribution from sparse samples.

Passing tests validates software behavior under declared scenarios, not the empirical validity of scenario probabilities, supplier lead times, costs or maintenance demand.
