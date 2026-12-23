# MEPO Roadmap

The roadmap prioritizes decisions the platform actually controls. Outsourced repair stages, contractor capacity, repair duration, and repair quality are external observations; the core model does not schedule contractors or technicians.

## 0.25 — Operational State Reconciliation

- **0.25.0 — Asset operational state:** reconcile one state per physical asset from asset, listing, rental, and outsourced-repair snapshots. This increment is implemented and verified.
- **0.25.1 — Inventory and order pipeline:** reconcile warehouse stock, equipment/spare-part balances where the platform owns procurement, and pending/delayed/failed open purchase orders. Carry in-transit receipts forward without double-counting sunk purchase costs.
- **0.25.2 — Rolling-horizon state diff:** compare consecutive reconciled snapshots, report material state changes, detect duplicate recommendations, and produce a re-rooted planning input. Execute no PO, booking, or dispatch action. This increment is implemented and verified.

## 0.26 — Empirical Outsourced-Service Calibration

Estimate response delay, queue time, end-to-end turnaround, cost distribution, rework, and service-level reliability from actual provider cases. Open cases remain right-censored; quoted SLA and realized service time are kept separate. Results are descriptive unless a credible causal design is available.

## 0.27 — Risk-Aware Asset Availability and Capacity

Combine demand, asset failure, outsourced-service turnaround distributions, rental commitments, and asset acquisition/replacement decisions. Optimize platform-controlled asset capacity and availability under service risk. Do not optimize contractor queues.

## 0.28 — Multi-Location Integrated Operations

Integrate asset positioning, platform-controlled transfers, fleet capacity, and time-dependent availability across equipment categories and geographic zones. External service availability enters as a capacity state or uncertainty input.

## 0.29 — Marketplace Economics and Strategic Behaviour

Extend the observational listing-choice and owner-offer models only when data support credible identification. Separate platform commission revenue, owner economics, customer outcomes, and marketplace welfare. Do not present descriptive associations as causal policy effects.

## 0.30 — Unified Financial Planning

Combine asset capex, lifecycle economics, marketplace contribution, logistics cost, external service cost, working capital, NPV, and downside risk with explicit payer attribution.

## 0.31 — Validation and Experiment Framework

Add backtesting, out-of-sample evaluation, sensitivity analysis, policy comparisons, and explicit model failure diagnostics. Synthetic tests remain software evidence, not market validation.

## 1.0 — Validated Integrated Decision Research Framework

A reproducible, validated decision framework covering marketplace economics, owned/independent capacity, asset lifecycle, availability, inventory, and platform-controlled logistics. Live customer services and repair execution remain outside scope.
