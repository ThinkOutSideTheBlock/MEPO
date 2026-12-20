# MEPO 0.6.0 — Supplier Offer Response and Fulfillment Reliability

## Purpose and boundary

MEPO 0.6 estimates how independent owners respond when the platform actually sends a supply offer and whether accepted supply is subsequently fulfilled. It is a descriptive estimation layer, not a supplier portal, dispatch workflow, participation forecast for uncontacted owners, or causal commission-response model.

The observation grain is **one actual offer event sent to one independent owner for one listing/asset and one customer request**. A retry is a new row only when the platform genuinely issued a distinct new offer. Never create offer rows for owners/listings that were not contacted.

## Outcomes and denominators

### Response stage

| `response_status` | Meaning | Response-rate denominator? | Response numerator? | Accepted? |
|---|---|---:|---:|---:|
| `accepted` | Owner accepted all requested units | Yes | Yes | Yes |
| `partially_accepted` | Owner accepted some requested units | Yes | Yes | Yes |
| `rejected` | Owner explicitly declined | Yes | Yes | No |
| `no_response_expired` | Response deadline passed without a response | Yes | No | No |
| `withdrawn_by_platform` | Platform withdrew before owner response | No | No | No |
| `customer_cancelled_before_response` | Customer cancelled before owner response | No | No | No |
| `pending` | Response opportunity is still open | No | No | No |
| `unknown` | Historical outcome cannot be established | No | No | Unknown |

Definitions:

- **Response rate** = (accepted + partially accepted + rejected) / (accepted + partially accepted + rejected + no-response-expired).
- **Acceptance given response** = (accepted + partially accepted) / (accepted + partially accepted + rejected).
- **Accepted-offer rate** = (accepted + partially accepted) / all response-eligible offers, with timeouts included as non-acceptances.
- **Unit acceptance rate** = accepted units / requested units among response-eligible offers.

### Fulfillment stage

Accepted offers then have a separate `fulfillment_status`:

| Status | Treatment in owner reliability |
|---|---|
| `fulfilled` | Fully fulfilled; included as a success |
| `partially_fulfilled` | Included as a resolved outcome; counts as not fully fulfilled, and fulfilled units are retained |
| `owner_cancelled`, `owner_no_show`, `owner_unable` | Included as owner-attributable failures |
| `customer_cancelled_after_acceptance`, `platform_cancelled_after_acceptance` | Excluded from owner-reliability denominator |
| `pending`, `unknown` | Excluded until resolved / permanently unresolved |
| `not_applicable` | Required when no owner acceptance occurred |

- **Full-fulfillment rate** = fully fulfilled accepted offers / accepted offers with a known owner-attributable fulfillment outcome.
- **Owner-attributable failure rate** = owner-cancelled + owner-no-show + owner-unable / same resolved accepted-offer denominator.
- **Unit fulfillment rate** = fulfilled units / accepted units among those same resolved outcomes.

A customer or platform cancellation after acceptance is not evidence that the supplier failed. A customer cancelling before a response is not a supplier rejection. `no_response_expired` is a failure to obtain an answer by the declared deadline; do not code a still-open request as a timeout.

## Required fields and source rules

The CSV template is `data/templates/estimation/supplier_offer_events_template.csv`. The Python/Pydantic contract and matching JSON Schema are canonical. All timestamps require ISO-8601 with an explicit timezone offset. `owner_id`, `listing_id`, `asset_id`, `request_id`, `contract_id` and `rental_id` must be stable pseudonymous IDs; never put owner/customer names, phone numbers, national IDs, bank details, exact addresses or medical information in the file.

- `offer_id`: unique ID for one actual offer sent.
- `request_id`: link to the original customer demand request. It is required for customer-linked contexts and may be blank only for a genuine `capacity_probe`.
- `owner_id`, `listing_id`, `asset_id`: identify the independent supplier and exact offered equipment. Do not mix multiple owners/assets in one event.
- `channel`: must be `third_party_listing`; platform-owned inventory is outside this supplier-response estimator.
- `contract_id`: effective supplier contract version, when recoverable.
- `offer_context`: customer-selected listing, shortlist, operational recovery, or capacity probe. Do not pool these contexts blindly in later causal analysis.
- `offered_at`, `response_due_at`, `requested_start_at`: actual sent/deadline/required-start timestamps.
- `requested_units`, `accepted_units`, `fulfilled_units`: integer physical counts within the same equipment category. A full acceptance must accept all requested units; a partial acceptance must accept a strict subset.
- `response_reason`: use only a recorded reason. `not_recorded` means the source has no reliable reason; do not guess.
- `rental_id`: link to the delivered rental when a fulfillment record exists.

## Estimator and outputs

Run:

```bash
python -m examples.estimation.run_supplier_reliability_estimator \
  --input /path/to/supplier_offer_events.csv \
  --output-dir /path/to/supplier-results \
  --provenance observed \
  --provenance-note "Source export, extraction date, response timeout rule"
```

Outputs:

- `supplier_reliability_report.json`: overall estimates, owner-level estimates, offer-context estimates, category/location estimates, owner × category × location estimates, exact binomial intervals at the configured confidence level, latency summaries, provenance and SHA-256 hashes.
- `supplier_reliability_summaries.csv`: the same grouped summaries in tabular form.

The model reports descriptive rates for each group. It does not claim that the observed owner differences are caused by commission, owner characteristics or platform policies.

## Inference limitations

1. The sampling frame is offers actually sent; owners not contacted and listings not considered are outside the data.
2. Exact Clopper–Pearson intervals are event-level binomial intervals. Repeated offers to the same owner are not cluster-adjusted; these intervals can be too narrow when observations are correlated.
3. Offer selection is made by the platform and may depend on owner/listing history, location, urgency or prior reliability. Cross-owner comparisons are descriptive, not randomized comparisons.
4. The estimator does not model commission changes, strategic owner participation, owner pricing, capacity inventory over time or substitution between suppliers.
5. Very small owner samples should not be ranked or used for automatic exclusion. A group with few observations is shown with wide uncertainty and a warning.
6. `capacity_probe` events are summarized separately from customer-linked offer contexts. Do not mix their response rates in policy analysis.
7. The current estimator does not automatically reconcile `owner_id`, `listing_id`, `asset_id` or `contract_id` against the P0 asset/contract registries; validate those cross-file links before interpreting segment-level results.

All synthetic rows and the synthetic demo are software-validation fixtures, never marketplace evidence.
