# MEPO 0.8.0 — Distributionally Robust Sourcing and Service Reliability

**Status:** Implemented finite two-stage distributionally robust MILP with an optional system-service chance constraint.

**Implementation:** `mepo.economics.stochastic_sourcing.solve_integrated_sourcing`

**Comparisons:** `compare_nominal_and_robust_sourcing`

**Currency:** Toman.

## 1. Decision question

The 0.7 model optimized against one analyst-supplied nominal probability vector. Version 0.8 asks how the owned-asset purchase decision changes when those scenario probabilities are themselves uncertain within documented lower/upper bounds.

The decision maker supplies a set of joint demand/supplier-capacity states and an interval for each state's probability. The model chooses one common first-stage owned-purchase vector that maximizes the worst expected NPV over all probability distributions in that interval set. Scenario-specific fulfilment remains a recourse decision after the joint state is observed.

An optional chance constraint additionally limits the probability of missing a system-level fulfilment target.

## 2. Scope and preserved business rules

1. Independent owners set their own listing asking prices. MEPO uses those values as inputs and does not change them.
2. The platform controls the rental rates of its owned assets.
3. A customer-selected listing channel is fixed in each demand cohort. The model never substitutes an owned listing for a third-party listing or vice versa.
4. Third-party capacity is an exogenous net capacity envelope by state, segment and day.
5. The same owned-purchase quantities apply to all uncertainty states.
6. Fulfilment quantities are integer, state-contingent recourse decisions.
7. The model remains a strategic analytical model, not a live reservation, owner-contact or dispatch workflow.

## 3. Probability ambiguity set

For each state `ω`, the input retains a nominal probability `pω` and may provide bounds `lω` and `uω`.

The admissible probability set is the interval-simplex (box-simplex):

\[
\mathcal Q = \left\{q:\sum_\omega q_\omega=1,\quad
l_\omega\le q_\omega\le u_\omega\ \forall\omega\right\}.
\]

The input contract requires the nominal probability to lie inside its interval. The set must be nonempty. The lower and upper bounds must be supplied together for each state. If both are omitted, MEPO sets `lω = uω = pω`; the robust expectation then equals the 0.7 nominal expected value.

**These bounds are analyst-defined ambiguity bounds, not statistical confidence intervals by default.** They should be calibrated from documented resampling, estimation error, scenario sensitivity or expert stress assumptions. Do not copy model confidence intervals directly without explaining how they translate into joint-state probability uncertainty.

## 4. Robust objective and exact linearization

Let `NPVω` be the scenario NPV computed by the 0.7 cash-flow and capacity model. The distributionally robust expected value is:

\[
\underline{E}[NPV]=\min_{q\in\mathcal Q}\sum_\omega q_\omega NPV_\omega.
\]

Let `R = 1 - Σω lω` and `vω = uω - lω`. Substituting `qω = lω + rω` gives an inner bounded probability-allocation LP. Its dual yields the exact representation:

\[
\underline{E}[NPV]=\sum_\omega l_\omega NPV_\omega
+R\lambda+\sum_\omega v_\omega w_\omega,
\]

subject to:

\[
\lambda\in\mathbb R,\qquad
w_\omega\le0,\qquad
w_\omega\le NPV_\omega-\lambda.
\]

The dual variables are included in the extensive-form MILP. Therefore, for the supplied finite state set, the probability-ambiguity part is solved exactly; no grid search over probability vectors is used. After optimization, a greedy allocation of the remaining probability mass to the lowest-NPV states reconstructs one worst-case probability vector for the report.

### CVaR treatment

The objective is:

\[
\max\;\underline{E}[NPV]
-\lambda_r\,CVaR^{p}_{\alpha}\left(\max(0,T-NPV)\right).
\]

`CVaR` remains evaluated under the nominal probabilities `pω` in version 0.8. This is intentional and explicitly reported. The model is distributionally robust in its expected-NPV component, but it does not yet maximize worst-case CVaR over the probability ambiguity set. `risk_aversion_weight`, target `T`, and confidence `α` are decision-maker inputs, not parameters learned from customer or supplier records.

## 5. Optional robust system-service chance constraint

Activate the constraint by supplying both:

- `minimum_system_fulfilment_rate = ρ`, where `0 < ρ ≤ 1`;
- `chance_constraint_epsilon = ε`, where `0 ≤ ε < 1`.

For state `ω`, let total demand be `Dω`, fulfilled units be `Fω`, and `Kω = ceil(ρDω)`. The model uses a binary state-failure indicator `gω` and two integer linking inequalities so that:

- `gω = 0` exactly when `Fω ≥ Kω`;
- `gω = 1` exactly when `Fω ≤ Kω − 1`.

It then imposes:

\[
\sum_\omega u_\omega g_\omega\le\epsilon.
\]

Because every admissible probability satisfies `qω ≤ uω`, this is a sufficient robust guarantee that the service-target failure probability is at most `ε` for every distribution in `Q`.

**The bound is conservative.** `Σ uω gω` can be larger than the exact maximum failure probability over the interval-simplex. It may therefore reject a policy that would pass the exact robust chance constraint. This is a safe upper bound, not an exact robust probability calculation.

The chance constraint applies to aggregate demand in each joint state. Existing `minimum_fulfilment_rate` values remain separate hard per-cohort/per-state floors; the new chance constraint does not silently relax them.

## 6. Three-way policy comparison

`compare_nominal_and_robust_sourcing` produces three policies using the same joint state data:

1. **Deterministic reference-state policy:** choose purchases by solving only the highest-nominal-probability joint state (or a user-selected `reference_state_id`). Freeze those purchases and evaluate them over the full original state set, with recourse decisions still optimized by state.
2. **Nominal stochastic policy:** solve all supplied states using fixed probabilities `qω = pω`.
3. **Distributionally robust policy:** solve all supplied states using the interval-simplex probability set.

The deterministic reference policy is not a mean-state or expected-value approximation. It is a transparent single-state benchmark; the full-state evaluation is the relevant comparison. The helper also reports the reference-state plan separately from its full-state evaluation.

The comparison is only like-for-like if the state set, scenario cash flows, service settings, discount rate, budget and recourse timing are identical. When a deterministic reference policy violates the chance constraint during full-state evaluation, that evaluation is reported infeasible rather than repaired.

## 7. Data contract updates

### `sourcing_uncertainty_states_template.csv`

New optional columns:

- `probability_lower_bound`
- `probability_upper_bound`

Populate both or neither for each state. Blank bounds mean a point interval at the nominal probability.

### `sourcing_scenario_metadata_template.json`

New optional fields:

- `minimum_system_fulfilment_rate`
- `chance_constraint_epsilon`

Populate both to activate the robust system-service chance constraint; leave both `null` to disable it.

The CSV assembler validates paired bounds and the canonical scenario contract before writing JSON. `run_integrated_sourcing.py --compare-nominal` also writes `nominal_vs_robust_comparison.json`.

## 8. Output interpretation

The result distinguishes:

- `expected_npv_toman`: nominal expected NPV of the selected robust policy;
- `robust_expected_npv_toman`: worst-case expected NPV over the interval-simplex;
- `worst_case_probability` per state: one minimizing admissible distribution for the reported scenario NPVs;
- `cvar_shortfall_toman`: nominal-probability CVaR shortfall;
- `nominal_service_violation_probability`: observed service-failure mass under nominal probabilities;
- `conservative_service_violation_probability_bound`: sum of state upper bounds over service-failing states.

A zero solver gap establishes optimality only for the implemented finite MILP and supplied inputs. It does not validate the state-generation method, bounds, forecasts, accounting assumptions or market behavior.

## 9. Important limitations

- Joint demand and supplier-capacity state construction remains analyst-supplied; 0.8 does not automatically estimate it from raw 0.4–0.6 records.
- Probability intervals are not automatically calibrated and are not confidence intervals unless an explicit statistical method establishes that interpretation.
- CVaR remains nominal-probability CVaR; worst-case CVaR is future work.
- The robust chance constraint uses a conservative sum-of-upper-bounds guarantee, not the exact worst-case failure probability.
- Recourse retains the 0.7 perfect-information assumption: the joint state is observed before fulfilment quantities are selected.
- Third-party capacity is aggregate by segment/day/state; individual owner scheduling, within-state dependence and offer-level decisions are not modeled in this MILP.
- No causal inference is made about commission, price, owner incentives or customer choice.
- Cash flow remains pre-tax, unlevered and nominal; working capital, inflation, financing, taxes and payment settlement timing are outside scope.

## 10. Reproduction

```bash
python -m examples.portfolio.build_toy_stochastic_sourcing_scenario
python -m examples.portfolio.run_toy_stochastic_sourcing
python -m examples.portfolio.run_integrated_sourcing --help
python -m scripts.export_sourcing_schemas
python -m pytest -q tests/test_stochastic_sourcing.py
```

All toy inputs and outputs are synthetic software-validation fixtures, not observed market evidence or purchase recommendations.
