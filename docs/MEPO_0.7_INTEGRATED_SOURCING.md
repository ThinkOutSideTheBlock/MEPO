# MEPO 0.7.0 — Scenario-Based Integrated Sourcing and Owned-Fleet Optimization

**Status:** Implemented stochastic MILP research model.
**Implementation:** `mepo.economics.stochastic_sourcing.solve_integrated_sourcing`
**Model class:** Two-stage stochastic mixed-integer linear program (extensive form).
**Decision scope:** Shared owned-fleet acquisition before uncertainty; state-contingent fulfilment after the joint demand/supply state is observed.
**Currency:** Toman.
**Baseline:** MEPO 0.6.0; deterministic economics and listing-channel margin logic are reused from the 0.3.1 portfolio model.

## 1. Decision question

Given a finite set of joint demand and third-party supply states, what owned assets should the platform acquire before the state is known, and how much demand can be fulfilled after demand and net supplier capacity are revealed, while maximizing risk-adjusted platform NPV?

MEPO 0.7 turns the deterministic 0.3.1 portfolio model into a scenario-based model. A single purchase quantity is selected for each segment and is shared by every state. Fulfilment quantities can differ across states.

## 2. Business rules preserved

1. Independent owners set their own listing asking prices. Those values are inputs; MEPO does not optimize them.
2. The platform sets the rental rate for assets it owns.
3. Customers select specific listings. Demand cohorts are already allocated to `owned_listing` or `third_party_listing` before optimization. No customer, request, or cohort is moved to another channel to make the plan feasible.
4. Third-party capacity is a net aggregate supply envelope for each state × segment × day. It is not a purchase variable and is not created by owned-asset procurement.
5. The common owned-fleet purchase decision is made before uncertainty is revealed. Scenario-specific fulfilment is a recourse decision.
6. Existing owned-asset acquisition costs are sunk; future carrying costs remain in the model. New purchases are paid at time zero and become available after procurement lead time.

## 3. Sets and indices

| Symbol | Meaning |
|---|---|
| `s ∈ S` | Equipment-category/location segment |
| `ω ∈ Ω` | Joint uncertainty state; probability `pω` |
| `k ∈ Kω` | Demand cohort in uncertainty state `ω` |
| `d ∈ {1,…,H}` | Planning day |
| `channel(k)` | Fixed selected-listing channel: owned or third-party |

A cohort is homogeneous in segment, channel, start/return/release dates, quoted rental amount, delivery fee and unit costs. `asset_release_day_exclusive` includes return handling, cleaning, inspection and other turnaround time.

## 4. Decision variables

First stage, before uncertainty:

\[
 b_s \in \mathbb{Z}_{\ge 0}
\]

`b_s` is the number of new owned assets purchased for segment `s`. The same `b_s` applies to every uncertainty state.

Second stage, after state `ω` is observed:

\[
 x_{k\omega} \in \mathbb{Z}_{\ge 0}
\]

`x_{kω}` is the aggregate number of requests in cohort `k` that can be fulfilled in state `ω`. It cannot exceed the demand or move to another listing channel.

For the CVaR linearization, when risk aversion is positive:

- `η ≥ 0`: threshold variable;
- `uω ≥ 0`: excess shortfall in state `ω`.

## 5. Per-rental contribution and scenario NPV

The per-rental contribution is identical to the deterministic portfolio model. Let `P` be the complete rental amount, `F` the delivery fee collected, `L` the total logistics cost, `v` the platform service cost, `r` the expected risk cost, `φ` the payment processing fee rate and `τs` the commission rate.

Owned listing:

\[
 m_k^{1P}=P_k+F_k-L_k-\phi(P_k+F_k)-v_k-r_k
\]

Third-party listing:

\[
 m_k^{3P}=\tau_s P_k+F_k-L_k-\phi(P_k+F_k)-v_k-r_k
\]

The supplier remittance is `(1−τs)Pk`; refundable deposits are excluded. The model uses management cash contribution, not an external financial-reporting revenue-recognition conclusion.

Let `δd=(1+r_a)^(-(d−1)/365)` for day-start operating cash flows and `δH^end=(1+r_a)^(-H/365)` for terminal residual value. The acquisition/carrying-cost coefficient per new unit is:

\[
 A_s=C_s+\sum_{d>L_s} h_s\delta_d-S_s\delta_H^{end}
\]

where `C_s` is acquisition capex, `L_s` procurement lead days, `h_s` daily fixed owned cost and `S_s` terminal residual value.

Existing-fleet fixed-cost present value is the scenario-invariant constant:

\[
 F_0=\sum_s\sum_{d=1}^{H}N^0_s h_s\delta_d
\]

Scenario NPV:

\[
 NPV_\omega=\sum_{k\in K_\omega}\delta_{start(k)}m_kx_{k\omega}-F_0-\sum_s A_sb_s
\]

Expected NPV is:

\[
 E[NPV]=\sum_{\omega\in\Omega}p_\omega NPV_\omega,\quad \sum_\omega p_\omega=1
\]

## 6. Downside-risk measure: CVaR of NPV shortfall

Let `T` be the user-supplied minimum NPV target and `α` the confidence level. Shortfall in state `ω` is:

\[
 L_\omega=\max(0,T-NPV_\omega)
\]

The weighted upper-tail CVaR is:

\[
 CVaR_\alpha(L)=\min_{\eta\ge0}\left[\eta+\frac{1}{1-\alpha}\sum_\omega p_\omega u_\omega\right]
\]

subject to:

\[
 u_\omega\ge T-NPV_\omega-\eta,\quad u_\omega\ge0
\]

The optimization objective is:

\[
 \max\; E[NPV]-\lambda\,CVaR_\alpha(L)
\]

`λ` is a decision-maker-supplied risk-aversion weight. It is not estimated from market data and is not a regulatory capital parameter. When `λ=0`, the model maximizes expected NPV while still reporting ex-post CVaR shortfall for the selected plan.

## 7. Constraints

### 7.1 Demand bounds and optional service floors

\[
 \lceil q^{min}_{k\omega}D_{k\omega}\rceil\le x_{k\omega}\le D_{k\omega}
\]

`minimum_fulfilment_rate` is a hard floor for each cohort in each state. The model reports infeasibility if these floors cannot be met; it does not silently relax them.

### 7.2 Owned fleet capacity

For each state, segment and day:

\[
 \sum_{k:\,segment(k)=s,\,channel(k)=1P,\,start(k)\le d<release(k)}x_{k\omega}
 \le N^0_s+b_s\mathbf{1}[d>L_s]-M_{sd}
\]

`Msd` is the number of existing owned units unavailable due to maintenance on day `d`.

### 7.3 Third-party capacity

\[
 \sum_{k:\,segment(k)=s,\,channel(k)=3P,\,start(k)\le d<release(k)}x_{k\omega}
 \le Q_{s\omega d}
\]

`Qsωd` is the net supply capacity supplied in the joint state. It should be prepared using the observed supplier-offer/fulfilment history, known owner availability, offer context and a documented scenario-generation method. It must not be constructed by multiplying a single aggregate reliability point estimate by a nominal capacity without documenting that approximation.

### 7.4 Capital budget and purchase bounds

\[
 \sum_s C_sb_s\le Budget,\qquad 0\le b_s\le B_s,\quad b_s\in\mathbb{Z}
\]

## 8. Scenario interpretation and recourse timing

Each uncertainty state is a **joint** state of demand and net third-party capacity. Correlation across categories, locations and days can be represented by putting those values together in the same state. Do not independently shuffle daily capacity rows if that destroys observed correlation.

The model assumes that the joint state is observed before the second-stage fulfilment quantities are chosen. This is a perfect-information recourse assumption. It is suitable only when the scenario represents information available before committing a specific listing to fulfilment. It does not model pre-confirmation inventory reservations, supplier notification latency, owner-specific dispatch, or real-time replanning.

## 9. Inputs and provenance

`IntegratedSourcingScenario` is the canonical Pydantic input. Each state includes:

- a positive probability; all state probabilities must sum to one;
- daily third-party net capacity for every segment;
- demand cohorts already assigned to the selected listing channel.

Each segment includes owned-fleet and lifecycle purchase economics plus daily owned maintenance unavailability.

The solver records input/config hashes, solver version, termination status and gap. JSON Schemas are under `schemas/sourcing/`.

The CSV templates under `data/templates/` are for a prepared scenario dataset. They are **not** a substitute for collecting raw events. The business team should continue collecting the P0 demand/rental/asset/financial/cost/contract/coverage tables, actual listing exposures and actual supplier offer events. The research analyst then constructs calibrated joint scenarios from those observations and records the transformation/provenance.

## 10. Explicit limitations

- This model does not itself estimate scenario probabilities or create demand/supply distributions from raw data.
- It does not fit the joint dependence between demand and supplier capacity. The analyst must construct joint states and probabilities.
- Third-party capacity is aggregate by segment/day. There are no owner-specific allocation or correlated owner-level failure decisions in the MILP.
- The 0.5 choice estimator is observational; a channel demand scenario is not a causal response to changing the owned fleet or commission.
- The 0.6 supplier estimator is descriptive for offers actually sent; it does not identify what would happen under a new commission/incentive policy or to uncontacted owners.
- Prices and commission rates are exogenous. The model does not change owner pricing or optimize platform policy.
- Fulfilment is aggregate by cohort. This is not a booking assignment, a guarantee, or permission to replace a customer's selected listing.
- CVaR shortfall depends on the target, confidence level and risk-aversion weight chosen by the analyst.
- The NPV is pre-tax, unlevered and nominal before working capital. Inflation, taxes, financing structure, payment settlement timing, and replacement purchases are excluded.
- No medical-device suitability, clinical safety, regulatory or legal validation is performed.

## 11. Reproduce the synthetic demonstration

```bash
python -m examples.portfolio.build_toy_stochastic_sourcing_scenario
python -m examples.portfolio.run_toy_stochastic_sourcing
python -m scripts.export_sourcing_schemas
python -m pytest -q tests/test_stochastic_sourcing.py
```

The current 21-day fixture has three deterministic synthetic joint states (`optimistic_supply`, `base_supply`, and `constrained_supply`). It is a software-validation example only. Its purchase recommendation, NPV and CVaR are not empirical findings or investment advice.
