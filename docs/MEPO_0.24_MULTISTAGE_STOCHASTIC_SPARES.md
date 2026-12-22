# MEPO 0.24 — Multistage Stochastic Spare Parts Planning

## Purpose

MEPO 0.23 used two-stage perfect-information recourse: all uncertainty was effectively revealed before emergency orders were selected. Version 0.24 replaces that assumption with an explicit finite scenario tree. At each information node, only events observed by the start of that node's day are known. Order and inventory decisions are represented once per node, so descendants inherit earlier decisions and non-anticipativity is enforced structurally.

## Information timing

A node is the information state at the start of an integer day. Its `corrective_demands` and `supplier_delivery_shocks` are observed before decisions are made at that node. Orders selected at the node may therefore react to same-day observations only when the declared lead time makes same-day receipt possible. They cannot depend on any event in a descendant node.

A tree has one root at day 0, edges advance exactly one day, child conditional probabilities sum to one, and every leaf is on `horizon_days - 1`. Unconditional node probabilities are the product of conditional probabilities along the root-to-node path.

## Decisions and inventory flow

At every information node, the model may place regular and emergency orders. There is one variable set per `(order_type, information_node, supplier-option)`, not one copy per complete leaf scenario. This is the core non-anticipativity device. Supplier daily capacities are shared across all SKUs ordered at the same information node; mutually exclusive branches do not simultaneously consume the same physical-day capacity.

For each part/location and node, inventory conservation is:

\[
I_{n}=I_{p(n)}+R^{reg}_{n}+R^{emg}_{n}-D^{PM}_{n}+U^{PM}_{n}-D^{corr}_{n}+U^{corr}_{n},
\]

where the root uses initial on-hand stock instead of parent inventory. Receipts are available at the start of their arrival day. Safety-stock shortfall, planned-maintenance part shortage, and corrective part shortage are separate variables and penalties.

A regular supplier shock is revealed at the node corresponding to the nominal arrival day. It applies to all orders from that supplier due on that day along the current history: `on_time` delivers on the nominal date, `delayed` moves receipt by the declared integer delay, and `failed` produces no receipt within the horizon. A shock observed on a day before an order's nominal arrival does not affect that order. Missing shock means on-time delivery.

At the root of a rolling-horizon replan, pre-existing committed POs are supplied as `initial_open_orders`. `pending` regular POs are still exposed to a supplier shock on their nominal due-day node; `delayed` POs carry a known revised expected-arrival day; `failed` POs generate no receipt. Their historical purchase cost is sunk and is not charged again, but their future receipts and in-transit quantities are included in each node inventory projection. Reconcile orders already received into current on-hand stock rather than leaving them open.

Emergency suppliers are assumed dependable at their declared lead time in this release. This is a modelling assumption, not a verified service guarantee.

## Objective and risk

Expected path costs include regular and emergency procurement, inventory holding, planned and corrective shortages, safety-stock deficits, and the fixed cost of a supplied preventive-maintenance plan. A path-wise CVaR term can be added:

\[
\min \mathbb{E}[C] + \lambda\,CVaR_{\alpha}(C).
\]

CVaR is reported even when `risk_aversion_lambda=0`; in that case it is diagnostic only. All costs are discounted at their decision/holding day. The fixed preventive plan is not rescheduled after branching in 0.24; its cost is included once on every path.

## Rolling-horizon operating protocol

The optimizer returns a policy indexed by information node. A live rolling-horizon cycle is:

1. At the start of the current planning window, load current stock, open orders, completed and pending maintenance, and a conditional scenario tree for the remaining horizon.
2. Solve the tree and execute only the orders/maintenance actions assigned to the current root node.
3. At the next day, replace forecasts with newly observed events, reconcile actual inventory and receipts, and create a new scenario tree whose root represents the new current state.
4. Solve again. Past orders are not reissued: they must be represented as open pipeline receipts or reconciled into the current inventory/pipeline state.

The software provides the node-policy optimizer and JSON CLI; it does not yet connect to live ERP/inventory feeds or execute purchase orders. External orchestration must refresh the state and build each new tree. Relative day 0 in a replan means “today,” not the original study start date.

## CLI

```bash
python -m examples.economics.run_multistage_spare_planner \
  --scenario data/synthetic/multistage_spares/multistage_spare_tree_scenario.json \
  --output-dir outputs/multistage_spares
```

Outputs: `multistage_spare_planning_result.json`, `node_orders.csv`, `open_orders_carried_forward.csv`, `node_inventory_projection.csv` (including open-order pipeline), and `leaf_path_costs.csv`.

## Scope and limitations

- The finite tree and its probabilities are analyst-authored; there is no automatic scenario generation or probability calibration.
- The tree is assumed to cover the declared planning horizon. Tree explosion is possible; node count is capped at 2,000.
- Emergency supplier disruption, partial fills, supplier refunds/claims, inter-location spare transfers and substitution between part numbers are not modelled.
- Preventive maintenance timing is fixed before branching. The model includes the selected plan's cost and consumes its declared parts, but it does not reassign maintenance tasks by node.
- Corrective demand is known at the start of its node day. Continuous-time revelation within a day is not represented.
- A `lead_time_days=0` order is treated as arriving at the start of the same node day; use only when same-day delivery is operationally supported.
- This is a scenario-tree policy optimizer. Live rolling-horizon operation requires a state-reconciliation layer and an external re-solve cycle.
- Synthetic outputs validate software behavior, not real supplier performance or business economics.
