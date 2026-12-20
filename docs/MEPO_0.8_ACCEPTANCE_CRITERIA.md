# MEPO 0.8 — Acceptance Criteria

## Mathematical validity

- The interval-simplex ambiguity set requires paired lower/upper bounds, nominal probability inclusion, and a non-empty feasible set.
- Degenerate intervals (`lower = upper = nominal`) reproduce the 0.7 nominal expected-NPV objective and solution.
- The robust expected-value dualization matches an independent worst-case probability allocation oracle on small instances.
- The reconstructed worst-case state probabilities sum to one and remain inside every state interval.
- The reported robust expected NPV reconciles to the scenario NPVs and reconstructed worst-case probabilities.
- The risk-adjusted objective reconciles to robust expected NPV minus nominal-probability CVaR shortfall.
- The CVaR formulation remains nominal-probability based and is labelled accordingly.

## Chance constraint

- The service target and epsilon must be supplied together.
- State failure indicators are equivalent to aggregate fulfilment being below `ceil(rate × demand)`.
- The conservative sum of upper state-probability bounds for failed states does not exceed epsilon.
- A small feasible hand example at the probability boundary passes.
- A small infeasible example above the probability boundary is reported infeasible.
- Existing cohort-level hard fulfilment floors remain active and are not relaxed.

## Policy comparison

- Nominal stochastic comparison fixes probability bounds to nominal probabilities and otherwise retains all input data.
- Robust stochastic comparison uses the supplied intervals.
- The deterministic reference-state policy is optimized on one selected joint state, then its first-stage purchases are fixed and evaluated across the full original state set.
- The reference-state policy is not described as an expected-value/mean-state approximation.
- Fixed purchase quantities are validated against integer, segment, maximum-purchase and shared-budget requirements.

## Input/output and reproducibility

- CSV assembler accepts paired optional probability bounds and rejects one-sided blanks.
- Scenario metadata accepts both chance parameters or neither.
- Input/output JSON Schemas are regenerated and validated.
- Run metadata hashes include the 0.8 model version and locked purchase quantities where used.
- Synthetic examples are deterministic and clearly identified as synthetic.
- The package version, Python package version, changelog and documentation all report 0.8.0.
- Full suite passes using both `python -m pytest -q` and `pytest -q`.
- `git diff --check` passes and the committed working tree is clean.

## Interpretation safeguards

- Probability ambiguity bounds are not presented as statistical confidence intervals unless independently justified.
- Joint scenario generation and probability calibration remain analyst responsibilities.
- The service chance constraint is explicitly identified as conservative due to the sum-of-upper-bounds relaxation.
- CVaR is explicitly identified as nominal-probability CVaR in 0.8.
- Perfect-information recourse and aggregate third-party capacity assumptions remain disclosed.
- Synthetic outputs are not market estimates or purchasing recommendations.
