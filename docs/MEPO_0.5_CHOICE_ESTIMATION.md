# MEPO 0.5.0 — Listing Choice Estimation

## Purpose and boundary

MEPO 0.5 adds an observational model for how a customer chooses among listing alternatives that were actually displayed at one decision moment, or makes no purchase. It is intended to estimate relative preference associations for:

- quoted total price (rental + delivery + platform service fee);
- refundable deposit, kept separate from revenue;
- expected delivery time;
- displayed rank;
- owned versus independent-owner channel;
- availability confirmation at the moment of exposure;
- quality verification at the moment of exposure.

This is a pooled multinomial-logit baseline. It is not a causal price-elasticity model, a market-wide demand forecast, a supplier-response model, or a recommendation engine. Synthetic outputs validate software only.

## Observation grain and outcome semantics

`listing_exposures_template.csv` has one row per listing alternative actually shown in one decision set. Every row sharing a `choice_set_id` must describe the same request, customer, exposure moment, equipment category, location, requested start/duration, and decision resolution. Every displayed alternative must appear once; no unshown listing may be reconstructed into the set.

The 0.5 contract adds two fields:

- `request_id`: optional link to the corresponding P0 demand request. Populate it whenever the mapping is known.
- `decision_resolution`: repeated with the same value on every row in the set.

Allowed resolution values:

| Value | Meaning | `chosen` requirement | Used by estimator? |
|---|---|---|---|
| `selected` | Customer selected one of the displayed listings | Exactly one row is `true` | Yes |
| `no_purchase` | Decision is genuinely resolved and customer selected none | Every row is `false` | Yes, as the outside option |
| `pending` | Customer decision is still open | Every row is `false` | No |
| `unknown` | Outcome cannot be established from the source | Every row is `false` | No |

**Do not turn lack of a booking record into `no_purchase`.** An open follow-up is `pending`; a genuinely unrecoverable result is `unknown`. A `no_purchase` outcome should be based on an explicit customer response or a documented, consistently applied follow-up/closure rule. Store that rule in the provenance note / data-preparation notes.

If a customer is shown a materially different set at a later moment, create a new `choice_set_id`. Use `request_id` to link those decision moments back to the same demand request. Do not mix the rows from different moments into one set.

## Utility specification

For listing alternative \(j\) in choice set \(i\):

\[
U_{ij} = \alpha + \beta_p P_{ij} + \beta_d D_{ij} + \beta_t T_{ij}
+ \beta_r R_{ij} + \beta_c C_{ij} + \beta_a A_{ij} + \beta_q Q_{ij} + \varepsilon_{ij}
\]

The no-purchase alternative has normalized utility \(U_{i0}=0+\varepsilon_{i0}\). The probability of each displayed listing or no-purchase is the multinomial-logit softmax across the alternatives in that choice set.

| Variable | Model scale / meaning |
|---|---|
| \(P\) | `quoted_total_toman / 100000` |
| \(D\) | `refundable_deposit_toman / 100000` |
| \(T\) | `expected_delivery_hours / 24` |
| \(R\) | `displayed_rank - 1` (first position = 0) |
| \(C\) | 1 for `third_party_listing`, 0 for `owned_listing` |
| \(A\) | 1 when availability was confirmed at exposure, otherwise 0 |
| \(Q\) | 1 when quality was verified at exposure, otherwise 0 |

The listing-option intercept \(\alpha\) captures the average utility shift of a displayed listing relative to no-purchase. It is not an asset-ownership premium. The `is_third_party` coefficient is the modelled third-party-vs-owned utility association, conditional on the other included attributes.

The total quote is required to reconcile as rental + delivery + platform service fee. The refundable deposit is not added to quoted revenue; it is a separate customer cash/friction attribute. ETA is only included when complete for every included resolved exposure. Features that are constant or exactly linearly dependent in the supplied sample are dropped and reported rather than assigned unstable coefficients.

## Outputs

`choice_model_report.json` contains:

- input-data SHA-256 and model-configuration SHA-256;
- number of received, included, pending and unknown choice sets;
- alternative/selected/no-purchase counts;
- coefficient, standard error, z statistic, p value, odds ratio and 95% odds-ratio interval;
- log likelihood, null log likelihood, McFadden pseudo-R², AIC and BIC;
- observed and predicted owned, third-party and no-purchase shares overall and by equipment-category/location segment;
- feature omissions, convergence status and warnings.

`choice_probabilities.csv` contains one row for every displayed listing plus one explicit no-purchase alternative per included set. Probabilities within each choice set must sum to 1 (subject to numerical rounding). These are **in-sample fitted probabilities** for the supplied choice sets; 0.5 does not yet include a holdout test or out-of-sample forecast.

An odds ratio for `quoted_total_100k_toman` describes the change in the modelled odds of that listing versus no-purchase associated with a 100,000 Toman higher quoted total, holding the included attributes fixed. It is **not** a causal demand elasticity. For a listing-to-listing comparison, the relative utility depends on the difference in each alternative's attributes.

## Estimation limitations

1. **Observational prices:** prices are not randomized. Equipment condition, owner type, urgency, customer income, discounts and other omitted factors may affect both price and choice. Coefficients must not be interpreted causally.
2. **Selective exposure:** the model only sees alternatives the platform actually displayed. It cannot infer preferences for listings that were never shown.
3. **Ranking endogeneity:** the platform controls listing order; rank effects can reflect the ranking policy and omitted listing quality, not an isolated causal effect.
4. **IIA:** multinomial logit assumes independence of irrelevant alternatives. Similar listings may violate this assumption; nested/mixed logit or other choice models may be considered after real data are reviewed.
5. **Pooled preferences:** this baseline uses common coefficients across equipment categories and locations. Segment shares are reported, but the model does not fit separate segment-specific coefficients.
6. **Independent choice sets:** model-based standard errors treat `choice_set_id` as the independent sampling unit. Repeated customer IDs are flagged; uncertainty is not customer-clustered.
7. **No supplier response:** owner acceptance/rejection and capacity response to commission are not estimated here.
8. **No causal elasticity:** the reported price utility coefficient is not transformed into a causal own-price elasticity.

## Run on a prepared exposure file

```bash
python -m examples.estimation.run_listing_choice_estimator \
  --input /path/to/listing_exposures.csv \
  --output-dir /path/to/choice-results \
  --provenance observed \
  --provenance-note "Source, extraction date, resolution/follow-up rule"
```

The input must use the exact current header in `data/templates/estimation/listing_exposures_template.csv`. Validate it first by loading `ListingExposureRecord` rows and calling `validate_choice_sets`; the CLI performs both checks.

## Reproduce the synthetic demonstration

```bash
python -m examples.estimation.run_synthetic_choice_estimator
```

The deterministic demonstration uses 1,800 synthetic choice sets. Its known generating coefficients are recorded in `data/synthetic/choice/PROVENANCE.txt`. Its estimated coefficients, shares and probabilities are implementation checks only and must never be reported as observed marketplace behaviour.
