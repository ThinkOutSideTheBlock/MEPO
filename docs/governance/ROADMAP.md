# MEPO Roadmap

The roadmap prioritizes decisions the platform actually controls. Outsourced repair stages, contractor capacity, repair duration, and repair quality are external observations; the core model does not schedule contractors or technicians.

## 0.25 — Operational State Reconciliation

- **0.25.0 — Asset operational state:** reconcile one state per physical asset from asset, listing, rental, and outsourced-repair snapshots. This increment is implemented and verified.
- **0.25.1 — Inventory and order pipeline:** reconcile warehouse stock, equipment/spare-part balances where the platform owns procurement, and pending/delayed/failed open purchase orders. Carry in-transit receipts forward without double-counting sunk purchase costs.
- **0.25.2 — Rolling-horizon state diff:** compare consecutive reconciled snapshots, report material state changes, detect duplicate recommendations, and produce a re-rooted planning input. Execute no PO, booking, or dispatch action. This increment is implemented and verified.

## 0.26 — Empirical Outsourced-Service Calibration

**Implementation:** included in the MEPO 1.0.0 delivery; synthetic software verification is available. Empirical provider validity still requires observed source-reconciled cases.

Estimate response delay, queue time, end-to-end turnaround, cost distribution, rework, and service-level reliability from actual provider cases. Open cases remain right-censored; quoted SLA and realized service time are kept separate. Results are descriptive unless a credible causal design is available.

## 0.27 — Risk-Aware Asset Availability and Capacity

**Implementation:** included in the MEPO 1.0.0 delivery; scenario-based software tests are available. Scenario probabilities and realized recourse information are analyst-supplied. The annual discount rate uses `periods_per_year` (default one, i.e. annual periods); new purchases are assumed not to fail in-horizon, and availability shocks apply to the initial fleet.

Combine demand, asset failure, outsourced-service turnaround distributions, rental commitments, and asset acquisition/replacement decisions. Optimize platform-controlled asset capacity and availability under service risk. Do not optimize contractor queues.

## 0.28 — Multi-Location Integrated Operations

**Implementation:** included in the MEPO 1.0.0 delivery as an external service-availability adapter over the existing integrated solver. It inherits the solver's 24-hour planning period. Conditional scenario plans are not one nonanticipative policy.

Integrate asset positioning, platform-controlled transfers, fleet capacity, and time-dependent availability across equipment categories and geographic zones. External service availability enters as a capacity state or uncertainty input.

## 0.29 — Marketplace Economics and Strategic Behaviour

**Implementation:** included in the MEPO 1.0.0 delivery as participant-economics decomposition and optional observational evidence attachment. Third-party commission and delivery-fee treatment are explicit required inputs; refunds remain payer-unattributed until reconciled in the financial ledger. No strategic equilibrium or causal effect is claimed.

Extend the observational listing-choice and owner-offer models only when data support credible identification. Separate platform commission revenue, owner economics, customer outcomes, and marketplace welfare. Do not present descriptive associations as causal policy effects.

## 0.30 — Unified Financial Planning

**Implementation:** included in the MEPO 1.0.0 delivery as stakeholder cash-flow NPV, lower-tail risk and funding-need analysis. Opening-balance and detailed settlement timing assumptions remain explicit limitations.

Combine asset capex, lifecycle economics, marketplace contribution, logistics cost, external service cost, working capital, NPV, and downside risk with explicit payer attribution.

## 0.31 — Validation and Experiment Framework

**Implementation:** included in the MEPO 1.0.0 delivery. Only chronologically held-out observed data can support out-of-sample evidence; synthetic data remain software verification.

Add backtesting, out-of-sample evaluation, sensitivity analysis, policy comparisons, and explicit model failure diagnostics. Synthetic tests remain software evidence, not market validation.

## 1.0 — Integrated Decision Research Framework

**Implementation:** included in the MEPO 1.0.0 delivery as a reproducible report composition layer. The included synthetic demo is `synthetic_software_verified`, not empirically validated. Operational use remains conditional on representative observed data and out-of-sample validation.

A reproducible, evidence-aware decision research framework covering marketplace economics, owned/independent capacity, asset lifecycle, availability, inventory, and platform-controlled logistics. Empirical validation is a separate evidence gate requiring representative observed data and chronological holdouts. Live customer services and repair execution remain outside scope.
