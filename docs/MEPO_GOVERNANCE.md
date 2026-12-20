# MEPO Governance — Authoritative Project Charter

**Project:** Medical Equipment Marketplace Optimization Framework (MEPO)
**Current release:** 0.6.0
**Project class:** modular analytical research kernel / decision laboratory
**Not:** a marketplace product, booking backend, payment system, supplier portal, or live dispatch application.

## 1. Mission

MEPO is a reusable, data-driven framework for modelling and analysing economic, financial, game-theoretic and operations-research decisions in a hybrid medical-equipment rental marketplace. It is intended to support a real business through better investment and operating decisions, while remaining a reproducible research/optimization codebase suitable for technical review and a portfolio demonstration.

The business context contains two equipment-supply channels:

- independent owners set their own asking rental prices; the platform receives a percentage commission;
- the platform owns some equipment and sets flexible rental prices for those assets.

The customer-facing business is listing-based: customers choose a specific listing. MEPO must therefore not silently substitute another listing in a model that claims to preserve observed customer selection. The platform controls logistics analytically; vehicles may be owned or contracted.

MEPO consumes structured data, parameter sets and explicit assumptions. It produces validated analytical results, optimization decisions, scenario comparisons, sensitivities and reproducible reports. It does not implement marketplace transactions or live operations.

## 2. Non-goals

The following are outside the project:

- customer/supplier websites or mobile applications;
- production listing, reservation, booking, payment, payout or refund services;
- database locking, authentication, customer support or live dispatch;
- medical diagnosis, treatment selection, clinical triage or device certification;
- automatic changes to independent owners' asking prices;
- claims that synthetic data constitute empirical market evidence.

Small booking/task examples may exist as analytical adapters or fixtures. They must not become operational services or define the framework's mission.

## 3. Research architecture

1. **Data and Parameter Contracts:** canonical schemas, unit validation, scenario provenance and input hashes.
2. **Economics and Finance:** transaction contribution, cash flow, asset lifecycle, NPV, capital budgeting and working capital.
3. **Forecasting and Estimation:** demand, rental duration, extensions, returns, repair/failure, customer choice and supplier response.
4. **Operations Research:** inventory, capacity, allocation, routing, scheduling, maintenance and procurement planning.
5. **Marketplace Economics and Game Theory:** participation, customer choice, commission response, incentives and market design.
6. **Stochastic and Robust Optimization:** uncertainty-aware planning, chance constraints, scenario programming and risk measures.
7. **Simulation:** discrete-event digital twin and policy experiments.
8. **Experiments and Decision Analysis:** reproducible runs, baselines, sensitivity, Pareto comparisons and decision reports.

Each model is a separately validated module. MEPO does not require one monolithic formulation combining all model classes.

## 4. Current estimation capability (0.6.0)

MEPO 0.4.0 adds canonical empirical-data contracts, row-level CSV validation, monthly descriptive demand-arrival rates with Poisson confidence intervals, and Kaplan-Meier duration estimates with right-censored active rentals. MEPO 0.5.0 adds a pooled observational multinomial-logit model of actual listing exposures with an explicit no-purchase alternative. It excludes pending/unknown decisions and reports coefficient uncertainty and predicted channel/no-purchase shares. This is not a causal price-elasticity model and does not correct for price endogeneity, selective exposure, or rank endogeneity. Supplier response/fulfillment reliability is now covered descriptively in 0.6.0; causal commission response and repair survival remain deferred.

## 5. Model-development protocol

Every model must include:

1. a decision-focused problem statement and explicit non-goals;
2. sets, indices, parameters, decision variables, objective, constraints and units;
3. canonical input validation; missing values must not silently become zero or confirmed states;
4. at least one hand-calculated toy instance;
5. an independent oracle, enumeration, reference implementation or benchmark appropriate to the model;
6. adversarial/property tests for non-finite values, invalid signs, boundaries, infeasibility and invariants;
7. run metadata: model/version, status, optimality scope, assumptions, limitations, solver/version, input/config hashes and seed where relevant;
8. sensitivity analysis and explicit synthetic-versus-observed labelling;
9. reproducible commands and pinned dependencies.

`optimal` certifies only the mathematical formulation and scope passed to the solver. It does not validate data quality, real-world feasibility, or omitted assumptions.

## 6. Canonical numeric and unit policy

- All numerical inputs must be finite; NaN and ±Inf are invalid.
- Booleans are not numeric inputs.
- Negative costs are rejected unless represented as separately named subsidies, credits or revenues with explicit meaning.
- Money must carry an explicit currency. Historical and current fixtures use synthetic Toman unless provenance says otherwise.
- Rental durations and planning periods use integer days where specified.
- Routing times use minutes, distance uses kilometres, and route load is measured in normalized vehicle-capacity units, not kilograms.
- Inventory and asset quantities are integer physical counts within a defined equipment category/location segment.
- Priority weights are management scores, not currency or clinical triage.
- Financial cash flow basis (nominal/real), discount-rate basis, timing convention and exclusions must be explicit.

## 7. Shared model-result contract

Every result must expose, where applicable:

- model name/version and input-contract version;
- status/termination reason and objective value/unit;
- optimality scope;
- assumptions and limitations;
- data provenance, input/config hashes;
- solver/backend name/version, solver gap/time limit;
- candidate/route-column counts for enumeration-based models;
- random seed and replication count for stochastic/simulation models.

## 8. Current research kernel — 0.6.0

### 8.1 Inherited 0.1-G integrity kernel

- Pydantic contracts for analytical booking-feasibility, pricing, finance and routing inputs.
- Rejection of non-finite, Boolean-as-number and domain-invalid values.
- Platform-owned marginal-tier rate-card validation.
- Explicit financial inputs and reporting-treatment metadata.
- Deterministic single-day homogeneous-fleet pickup-and-delivery routing with signed stop-level load, DP route generation and set-partitioning MILP. Optimality is scoped to the generated columns and documented dominance assumptions.

### 8.2 Inherited 0.2.0 inventory model

`mepo.operations.inventory.solve_deterministic_inventory` solves a deterministic, single-category, single-location, finite-horizon inventory allocation model with known demand cohorts, known rental start/return periods and known exogenous supply arrivals/returns. It maximizes weighted fulfilled demand subject to integer stock balances. Weights are management service-priority scores, not clinical triage or a monetary objective.

### 8.3 0.3.1 asset portfolio economics model

`mepo.economics.portfolio.solve_asset_portfolio` solves a deterministic multi-segment MILP. It chooses the number of new owned assets purchased at time zero and aggregate fulfilment quantities for demand cohorts whose listing channel is already specified as owned or third-party.

The objective is **pre-tax, unlevered, nominal management cash-flow NPV before working capital**, conditional on supplied prices, costs, demand and capacities. It includes:

- owned rental revenue versus third-party percentage commission;
- supplier remittance as a transparent gross cash-flow ledger item;
- per-rental delivery/collection, payment, service and expected-risk costs;
- existing and new owned-asset future carrying costs;
- time-zero acquisition capex, procurement lead time and terminal residual value;
- daily owned availability including post-return cleaning/inspection/turnaround;
- exogenous third-party capacity and a global capital budget;
- a no-new-purchase baseline, incremental purchase NPV, segment decomposition and event-ledger reconciliation.

The model does **not** substitute between customer-selected channels, estimate customer choice, change owner prices, choose supplier participation/capacity, optimize future purchase timing or calculate a complete statutory accounting result. Transaction cash is simplified to the cohort start day; capex is time zero; carrying cost is day-start; residual value is horizon-end. Tax, debt financing, working capital, inflation escalation and intra-rental cash timing are excluded.

The 0.3 synthetic toy result is not a real investment recommendation. Real use requires observed demand, channel selection, supplier capacity, quotes, acquisition/lifecycle costs and calibrated logistics/service/risk inputs.

### 8.4 0.4.0 empirical estimation baseline

`mepo.estimation` adds canonical source-data contracts and strict CSV ingestion for demand requests, rental episodes, listing exposures, daily availability, assets, supplier contracts, financial transactions, costs, logistics observations, purchase quotes, extensions and service events. It implements:

- monthly descriptive request rates per 30 observed calendar days, including lost/no-availability requests and exact Poisson intervals;
- explicit segment-month exposure-day denominators so incomplete source coverage is not mistaken for zero demand;
- Kaplan-Meier rental-duration survival estimates with active rentals right-censored at the observation cutoff, plus restricted mean duration;
- a real-data batch validator and synthetic reproducible demonstration.

These are baseline descriptive estimators. They do not yet provide seasonal/weekday forecasts, causal stockout correction or informative-censoring/competing-risk treatment. Supplier response is handled separately by the 0.6 module. The data handoff contract is `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`.

### 8.5 0.5.0 observed listing-choice baseline

`mepo.estimation.choice.estimate_listing_choice` estimates a pooled multinomial-logit model from actual listing exposure sets. It uses an explicit outside/no-purchase alternative, observed quoted total, refundable deposit, expected delivery time, displayed rank, ownership channel, availability confirmation and quality verification. Choice sets must be explicitly resolved as `selected` or `no_purchase`; `pending` and `unknown` sets are excluded. Results include model-based coefficient uncertainty, per-alternative probabilities and observed/predicted owned, third-party and no-purchase shares overall and by category/location.

The estimator is observational, assumes IIA and common coefficients across segments, and treats each `choice_set_id` as independent for its standard errors. It does not provide causal price elasticity, correct selective exposure or ranking endogeneity, fit customer-clustered/mixed logit models, or estimate supplier behaviour. Its synthetic demonstration is a software check only. See `docs/MEPO_0.5_CHOICE_ESTIMATION.md` and `docs/MEPO_0.5_ACCEPTANCE_CRITERIA.md`.

### 8.6 0.6.0 supplier offer-response and fulfillment reliability

`mepo.estimation.supplier.estimate_supplier_reliability` summarises actual offer events sent to independent owners. It separates response/acceptance from post-acceptance fulfillment, computes response, acceptance, full-fulfillment, owner-attributable failure and unit-level rates, reports response latency, and produces exact binomial intervals for event-level rates. It excludes still-pending/unknown/pre-response-cancelled/withdrawn opportunities from response denominators; post-acceptance customer/platform cancellations and unresolved fulfillment are excluded from owner reliability.

The sampling frame is offers actually sent, not all owners or all active listings. Offer targeting is endogenous to platform selection. Repeated offers to the same owner are not cluster-adjusted in the exact intervals. The module does not estimate causal commission/incentive response, strategic participation, or dynamic capacity. Synthetic records are a software fixture only. See `docs/MEPO_0.6_SUPPLIER_RELIABILITY.md`, `docs/MEPO_0.6_ACCEPTANCE_CRITERIA.md`, and the Persian team handoff `docs/MEPO_0.6_TEAM_DATA_HANDOFF_FA.md`.

## 9. Roadmap

- **0.1-G — Mathematical integrity and data contracts:** complete hardening baseline; no new model.
- **0.2.0 — Deterministic multi-period inventory bridge:** delivered narrow model; one category/location, known demand/returns, no stochasticity or sourcing choice.
- **0.3.1 — Deterministic owned-asset portfolio economics:** delivered first purchase-vs-fixed-third-party-capacity planning model with NPV, lifecycle proxy costs, cash-flow ledger, baseline and one-factor sensitivity.
- **0.4.0 — Empirical data contracts and baseline estimation:** implemented descriptive demand-rate and Kaplan-Meier duration estimators with explicit coverage and censoring semantics.
- **0.5.0 — Listing-choice baseline:** delivered pooled observational multinomial-logit estimation from resolved actual listing exposures, with explicit no-purchase outcomes.
- **0.6.0 — Supplier response and fulfillment reliability:** delivered descriptive estimator for actual owner offers, acceptance, non-response, owner-attributable fulfillment failures and unit fulfillment. Causal policy response and owner-clustered inference are not yet implemented.
- **0.7.0 — Integrated two-stage stochastic sourcing:** shared owned-purchase decisions and state-contingent fulfilment across analyst-supplied joint demand/supply states.
- **0.8.0 — Distributionally robust sourcing:** interval-simplex uncertainty over state probabilities and a conservative robust system-service chance constraint.
- **0.9.0 — Discrete-event operational simulation:** stationary Poisson demand, fixed Listing choice, owner response/fulfilment, rental/extension/return, asset downtime and common-random-number policy experiments. This is a simulation prototype, not yet a calibrated digital twin.
- **0.10 — Simulation calibration and operational integration:** non-stationary/correlated arrivals, physical-asset identity across Listings, shared owner capacity, survival-based rental duration, and route-derived delivery times.
- **1.0 — Integrated research decision framework:** connect empirical estimates, strategic stochastic/robust sourcing, calibrated simulation, routing and lifecycle economics in comparable reproducible decision reports.

## 10. Unresolved data and business assumptions

- Observed demand and customer choice between owned and independent listings; the model code exists, but real exposure/decision data are still required for business estimates.
- Causal independent-owner participation and response to commissions/incentives; current 0.6 rates are descriptive for offers actually sent.
- Whether delivery fee is principal/gross or agent/net for external accounting, and how discount/refund/tax/chargeback adjust commission base.
- Driver compensation and realistic vehicle/fleet capacity conversion.
- Pre-start and post-rental buffers by equipment category.
- Owned lifecycle inputs: purchase/setup, useful life, resale value, maintenance, insurance, repair, downtime and replacement.
- Payment-processing fee base/rate and supplier settlement timing.
- Discount-rate basis consistent with nominal/real cash flows; inflation/escalation treatment for longer horizons.
- Cash timing for rental receipts, supplier remittance, logistics, cleaning and collection.

## 11. Governance rule

This file is the single source of truth for MEPO mission, scope, methods and roadmap. Model specifications may add detail but may not weaken shared input, unit, reproducibility or evidence standards. Historical audit documents are retained as history, not active specifications.
