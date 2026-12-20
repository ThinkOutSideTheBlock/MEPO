# MEPO 0.7 — Acceptance Criteria

A release candidate is acceptable only if all items below pass.

## Mathematical and business invariants

- One first-stage owned-purchase vector is shared across every uncertainty state.
- Fulfilment is state-specific, integer, and bounded by demand.
- Owned occupancy is bounded by initial fleet + arrived purchases − maintenance unavailability.
- Third-party occupancy is bounded by the correct scenario × segment × day capacity.
- Customer-selected channels are fixed; no owned/third-party substitution occurs.
- Purchase capex obeys one shared capital budget.
- Scenario probabilities are positive and sum to one.
- Scenario NPV, expected NPV, weighted CVaR shortfall and risk-adjusted objective reconcile independently.
- The no-purchase baseline uses the same scenario set, scenario probabilities, service floors and risk settings.
- Missing or infeasible minimum service constraints are reported; no silent relaxation.

## Validation and edge cases

- Reject duplicate segment/state/cohort IDs at the relevant scope.
- Reject incomplete state × segment capacity coverage.
- Reject non-finite numeric values, booleans in numeric fields and negative capacities/maintenance blocks.
- Reject malformed horizon lengths, invalid procurement timing and residual values above acquisition cost.
- Test one-state equivalence against deterministic portfolio behavior where inputs match.
- Test a two-state hand-calculated optimum and an independent exhaustive enumeration oracle.
- Test CVaR with probability mass at the VaR boundary and a risk penalty that changes the chosen purchase.
- Test third-party capacity does not substitute for owned listing demand.
- Test a hard service floor that causes infeasibility.

## Reproducibility

- Input and configuration hashes are recorded.
- HiGHS/SciPy versions and solver gap/termination are recorded.
- Synthetic scenario generation is deterministic and provenance-labelled.
- JSON Schema exports validate input and result payloads.
- Complete test suite passes under both `python -m pytest -q` and `pytest -q`.
- `git diff --check` passes and the working tree is clean after commit.

## Interpretation safeguards

- Synthetic values are never presented as observed market estimates.
- Joint scenario probability construction is documented and not invented by the optimizer.
- The perfect-information recourse assumption is explicit.
- CVaR settings are identified as decision-maker assumptions.
- Limitations about aggregate supplier capacity, observational channel demand, causal interpretation, taxes, inflation and working capital are stated.
