# MEPO 0.9 — Synthetic Event Simulation

**Provenance:** fully synthetic software-validation fixture; not observed market evidence.
**Replications:** 100 per policy; same base seed and request-level random marks for common-random-number comparison.

| Policy | Mean delivered | Mean fulfilment rate (selected) | Mean contribution (Toman) | Mean asset utilization |
|---|---:|---:|---:|---:|
| balanced_base | 59.94 | 0.293 | 71,612,446 | 0.716 |
| owned_heavy | 63.70 | 0.311 | 100,511,673 | 0.715 |
| marketplace_heavy | 61.21 | 0.299 | 56,970,763 | 0.679 |

## Per-listing results

| Policy | Listing | Channel | Owner | Capacity | Mean deliveries | Mean utilization | Mean contribution (Toman) |
|---|---|---|---|---:|---:|---:|---:|
| balanced_base | 3P-BED-A | third_party_listing | OWNER-A | 4 | 13.09 | 0.717 | 2,846,722 |
| balanced_base | 3P-VENT-A | third_party_listing | OWNER-A | 2 | 9.36 | 0.684 | 3,747,265 |
| balanced_base | 3P-VENT-B | third_party_listing | OWNER-B | 2 | 7.94 | 0.578 | 2,429,574 |
| balanced_base | OWN-BED-01 | owned_listing | — | 4 | 13.86 | 0.753 | 20,824,642 |
| balanced_base | OWN-VENT-01 | owned_listing | — | 3 | 15.69 | 0.776 | 41,764,243 |
| owned_heavy | 3P-BED-A | third_party_listing | OWNER-A | 3 | 10.24 | 0.744 | 2,227,186 |
| owned_heavy | 3P-VENT-A | third_party_listing | OWNER-A | 1 | 5.00 | 0.716 | 2,001,902 |
| owned_heavy | 3P-VENT-B | third_party_listing | OWNER-B | 1 | 4.41 | 0.638 | 1,349,675 |
| owned_heavy | OWN-BED-01 | owned_listing | — | 6 | 19.24 | 0.696 | 28,901,154 |
| owned_heavy | OWN-VENT-01 | owned_listing | — | 5 | 24.81 | 0.735 | 66,031,756 |
| marketplace_heavy | 3P-BED-A | third_party_listing | OWNER-A | 5 | 15.65 | 0.684 | 3,402,978 |
| marketplace_heavy | 3P-VENT-A | third_party_listing | OWNER-A | 3 | 13.26 | 0.645 | 5,307,681 |
| marketplace_heavy | 3P-VENT-B | third_party_listing | OWNER-B | 3 | 10.75 | 0.521 | 3,288,917 |
| marketplace_heavy | OWN-BED-01 | owned_listing | — | 3 | 10.69 | 0.781 | 16,063,673 |
| marketplace_heavy | OWN-VENT-01 | owned_listing | — | 2 | 10.86 | 0.798 | 28,907,514 |

## Accounting and interpretation boundary

Per-rental contribution follows the management contribution formula, but excludes purchase capex, owned fixed-cost carry, taxes, financing, refunds, deposits, working capital and full settlement timing. It is not NPV or a complete profit statement.
Do not infer that owned-heavy sourcing is economically superior from this demo: added owned capacity has no acquisition capex or fixed ownership carry in this simulator.
Policy changes only alter the capacities represented here; customer selection probabilities remain fixed and the simulator never switches a request to another Listing.

## Interpretation notes

- Poisson arrivals are stationary within each segment and horizon.
- Customer choice is a reduced-form probability over pre-specified listings; the model does not reconstruct unshown alternatives.
- Each listing has its own capacity pool; cross-listing physical-asset deduplication is not implemented.
- Owner capacity is represented by listing-level physical units; there is no strategic repricing or owner learning.
- Delivery delay is sampled exogenously; road routing, vehicle schedules and time-dependent traffic are not simulated.
- Rental duration is sampled from a lognormal distribution; this is a modelling choice, not automatically implied by Kaplan-Meier estimates.
- Contribution uses the management-accounting unit formula; taxes, refunds, deposits, working capital and full cash settlement are excluded.
- This is an analytical simulator, not a live reservation, payment, owner-contact or dispatch system.
