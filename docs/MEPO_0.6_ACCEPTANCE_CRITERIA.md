# MEPO 0.6.0 — Supplier Reliability Acceptance Criteria

## Scope

The release estimates descriptive response and fulfillment outcomes for actual offers sent to independent third-party equipment owners. It does not estimate participation among uncontacted owners, causal commission/incentive effects, or production supplier workflows.

## Data-contract acceptance

- One row represents one actual offer sent to one owner for one listing/asset.
- `offer_id` is unique; customer-linked contexts require `request_id`; only a genuine `capacity_probe` may omit it.
- `channel` is exactly `third_party_listing`; platform-owned inventory is not part of this estimator.
- All timestamps are timezone-aware; deadlines, response closure and fulfilment states are internally consistent.
- Accepted/partially accepted/fulfilled unit counts are integer physical counts and satisfy the contract's bounds.
- `unknown`, `pending`, owner decline, timeout, customer cancellation and platform withdrawal remain distinct states.

## Estimation acceptance

- Response rate denominator includes accepted, partially accepted, rejected and expired no-response offers.
- Acceptance given response uses accepted/partially accepted/rejected offers.
- Unit acceptance uses accepted units / requested units among response-eligible offers.
- Owner reliability only uses accepted offers with resolved outcomes attributable to fulfillment; post-acceptance customer/platform cancellations and pending/unknown outcomes are excluded.
- Full fulfillment, owner-attributable failure and unit fulfillment are reported separately.
- Overall, owner, offer-context, category/location, and owner × category × location summaries are emitted.
- Exact Clopper–Pearson intervals and confidence level are recorded; intervals are explicitly event-level and not clustered by owner.
- Input and configuration SHA-256 hashes, provenance label and warning list are present.

## Reproducibility and test evidence

- Deterministic 1,200-row synthetic fixture can be regenerated with:

  ```bash
  python -m examples.estimation.generate_synthetic_supplier_data
  python -m examples.estimation.run_synthetic_supplier_estimator
  ```

- Real/prepared CSV input can be estimated with `examples.estimation.run_supplier_reliability_estimator`.
- The complete repository test suite passes under both `python -m pytest -q` and `pytest -q`.
- Synthetic values are software checks only and must not enter real-business decision reports as observed estimates.

## Explicitly deferred

- Owner-clustered or hierarchical inference for repeated offers.
- Causal response to commission, incentives, or platform policies.
- Selection correction for platform-targeted offers and generalization to uncontacted suppliers.
- Dynamic capacity, inventory availability, supplier pricing and strategic participation models.
- Cross-file automated reconciliation against asset, listing, request and contract registries.
