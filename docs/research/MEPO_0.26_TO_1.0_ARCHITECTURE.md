# MEPO 0.26–1.0 Integrated Research Architecture

## Purpose and boundary

This delivery completes the roadmap implementation from 0.26 through 1.0 as a modular analytical research framework. It is not a customer-facing marketplace, booking/payment backend, ERP/WMS, clinical system, live dispatch service, procurement executor, or repair-management platform.

The platform controls its owned capacity, asset purchasing/replacement, platform-approved movements, marketplace service rules, and its own financial analysis. Independent owners control their assets and asking prices. Customer selection of a specific listing is not silently substituted. Safety, technical compatibility and formal release remain hard gates.

Outsourced contractors control acceptance, technicians, queues, repair duration and repair quality. MEPO observes these outcomes and uses external availability as a risk input; it does not schedule contractors, allocate technicians or optimize contractor queues.

## Phase implementations

### 0.26 — Empirical outsourced-service calibration

`mepo/estimation/outsourced_service_contracts.py` adds a separate event-timeline contract and explicit cost-link contract. Existing canonical cost events remain the source of monetary values. `mepo/estimation/outsourced_service.py` estimates ten stage durations using Aalen–Johansen cumulative incidence with right censoring and competing events. Response rejection is a response event for response latency and a competing event for end-to-end release. Stage entry occurs only after the origin milestone is observed. SLA response and provider-turnaround clocks are kept separate. Rework is counted only through explicit case links.

Actual costs are linked, not duplicated. Estimated cost records, missing transaction IDs and all records with repeated transaction IDs are excluded conservatively. Cost amounts are reported as recorded because the existing cost contract does not specify unit-price versus line-total semantics. This is a deliberate limitation, not an inferred accounting interpretation.

### 0.27 — Risk-aware asset availability and capacity

`mepo/operations/risk_capacity.py` formulates multi-period purchase/replacement decisions for platform-owned assets. Purchase quantities are shared first-stage decisions; service fulfillment is recourse by uncertainty scenario. Scenario state combines failed owned units, outsourced-service unavailability and a demand multiplier. Commitments receive a higher shortfall penalty than discretionary demand. Third-party capacity remains exogenous and cannot be filled with platform-owned units in this formulation. Optional CVaR penalizes upper-tail service loss.

The recourse has perfect information about each realized scenario. The solver output is not one nonanticipative multi-stage policy. Scenario probabilities and state paths are analyst inputs. Discounting applies an effective annual rate using `periods_per_year` (default `1`, which assumes annual planning periods); callers must set it for monthly/weekly horizons. Exogenous failure/service-unavailability shocks apply to the initial pre-horizon fleet only; newly purchased units are assumed available during their stated useful life and require a richer scenario contract to model purchase-specific failures. Outage counts exceeding the remaining initial fleet are rejected.

### 0.28 — Multi-location integrated operations

`mepo/operations/multilocation_risk.py` applies externally estimated asset-return availability to the existing integrated multi-location positioning, transfer and fleet solver. It evaluates conditional scenario plans and summarizes probability-weighted service. A returned asset becomes available at the declared planning-period opening. The adapter inherits the existing integrated solver's 24-hour planning-period requirement and converts periods to minutes using that declared duration. The adapter does not add contractor decisions.

Like 0.27, conditional plans use perfect information and do not constitute one nonanticipative operating policy selected before uncertainty is observed.

### 0.29 — Marketplace economics and strategic behaviour

`mepo/economics/marketplace.py` separates 1P and 3P GMV, platform-owned rental revenue, third-party commission, theoretical and observed owner remittance, platform management contribution, customer cash paid, owner cash margin, and explicitly qualified surplus proxies. Existing listing-choice and owner-offer estimation outputs can be attached as observational evidence. The module does not infer a strategic equilibrium or causal policy effect. Third-party GMV is not platform revenue.

Surplus proxies are not total welfare: values, externalities, capital costs and unobserved opportunity costs may be absent. Third-party commission rates (including explicit zero) and delivery-fee treatment (`gross_principal` versus `net_pass_through`) must be supplied explicitly. Refund payer attribution is not inferred by this module; refunds are shown separately and users must reconcile payer responsibility in the unified financial ledger before interpreting net contribution.

### 0.30 — Unified financial planning

`mepo/economics/unified_finance.py` models dated transfers between named stakeholders and reports nominal cash flow, NPV, lower-tail VaR/CVaR, and cumulative funding need. Settlement allocations and non-cash accruals remain visible but are not counted as cash movements. Cash source references must be unique to help prevent duplicate recognition. The cumulative funding calculation aggregates all transfers on the same date before measuring funding need; opening cash/debt balances and intraday settlement order are outside the first implementation. Repeated transaction IDs are counted and warned about, not automatically deduplicated, because multiple transfer legs can be legitimate components of one transaction; source references must be individually unique.

### 0.31 — Validation and experiments

`mepo/validation/experiments.py` provides chronological holdout metrics, a supplied-baseline comparison, policy scenario comparisons, lower-tail NPV, sensitivity ranges and failure diagnostics. Prediction and training timestamps must precede each target period. Baseline comparisons use the same subset with available baseline predictions, and `baseline_sample_count` reports that denominator. Synthetic provenance is explicitly software-only. Mixed/insufficient evidence does not qualify as observed out-of-sample evaluation.

### 1.0 — Integrated decision research framework

`mepo/research/decision_framework.py` assembles phase reports into one evidence-aware package with module input/output hashes, indicators, guardrails, warnings and limitations. It deliberately does not combine all decision variables into one monolithic globally optimal model. Readiness is reported as `synthetic_software_verified`, `not_empirically_validated`, or `conditional_research_ready`. The synthetic demo must report the first state; it must never label synthetic evidence as empirically validated.

## Reproducible synthetic run

From the repository root, with project dependencies installed:

```bash
python -m examples.research.run_mepo_1_0_synthetic_demo
```

Outputs:

- `outputs/1.0/mepo_1_0_integrated_report.json`
- `outputs/1.0/mepo_1_0_integrated_report.md`

The script is deterministic in its synthetic input fixtures. Solver libraries and platform-specific numerical environments can still affect low-level solver metadata.

## Data and privacy

The new service calibration templates are under `data/templates/outsourced_service/`. Never insert direct identifiers or clinical data. Preserve source references and known gaps. Do not invent milestone times, costs, SLAs, rework links, values or probabilities. Mark data provenance accurately.

## Release verification

Run targeted phase tests and the full repository test command. The complete suite can be run with `python -m pytest -q`. On constrained runners, execute test files in bounded batches and reconcile the total collected node count; a timeout is inconclusive, not a passing test and not a test failure. A release must also pass schema validation, compilation and `git diff --check`.

## Empirical release status

A complete software package is not the same as a validated empirical decision system. Actual provider data, marketplace transactions, asset failures, transfer costs and chronologically held-out outcomes are required before the framework can support empirical performance claims. The bundled synthetic runs demonstrate interfaces, contracts and algorithm mechanics only.
