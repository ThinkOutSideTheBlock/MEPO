# MEPO 0.10 — Synthetic Event Simulation

**Provenance:** fully synthetic software-validation fixture; not observed market evidence.
**Replications:** 100 per policy; identical temporal profiles and request-level random streams.
**Arrival process:** mean-normalized hourly and weekday piecewise-constant Poisson multipliers.
**Capacity:** shared physical asset identities and owner-wide capacity ceiling are enforced.

| Policy | Mean delivered | Fulfilment rate | Contribution (Toman) | Unique-asset utilization | Owner capacity utilization |
|---|---:|---:|---:|---:|---:|
| balanced_base | 54.00 | 0.269 | 69,808,233 | 0.636 | 0.732 |
| owned_heavy | 62.67 | 0.312 | 99,201,886 | 0.706 | 0.731 |
| marketplace_heavy | 48.96 | 0.244 | 52,823,918 | 0.537 | 0.693 |

## Per physical asset results

| Policy | Asset | Channel | Owner | Listings | Deliveries | Mean utilization |
|---|---|---|---|---|---:|---:|
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:1 | third_party_listing | OWNER-A | 3P-BED-A | 2.50 | 0.572 |
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:2 | third_party_listing | OWNER-A | 3P-BED-A | 2.52 | 0.548 |
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:3 | third_party_listing | OWNER-A | 3P-BED-A | 2.29 | 0.481 |
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:4 | third_party_listing | OWNER-A | 3P-BED-A | 2.08 | 0.422 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-A:1 | third_party_listing | OWNER-A | 3P-VENT-A | 3.77 | 0.547 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-A:2 | third_party_listing | OWNER-A | 3P-VENT-A | 3.57 | 0.519 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-B:1 | third_party_listing | OWNER-B | 3P-VENT-B | 4.08 | 0.597 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-B:2 | third_party_listing | OWNER-B | 3P-VENT-B | 3.76 | 0.555 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:1 | owned_listing | — | OWN-BED-01 | 3.65 | 0.781 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:2 | owned_listing | — | OWN-BED-01 | 3.56 | 0.757 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:3 | owned_listing | — | OWN-BED-01 | 3.24 | 0.743 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:4 | owned_listing | — | OWN-BED-01 | 3.27 | 0.698 |
| balanced_base | __mepo_synthetic_asset__:OWN-VENT-01:1 | owned_listing | — | OWN-VENT-01 | 5.30 | 0.797 |
| balanced_base | __mepo_synthetic_asset__:OWN-VENT-01:2 | owned_listing | — | OWN-VENT-01 | 5.16 | 0.770 |
| balanced_base | __mepo_synthetic_asset__:OWN-VENT-01:3 | owned_listing | — | OWN-VENT-01 | 5.25 | 0.748 |
| owned_heavy | __mepo_synthetic_asset__:3P-BED-A:1 | third_party_listing | OWNER-A | 3P-BED-A | 3.40 | 0.768 |
| owned_heavy | __mepo_synthetic_asset__:3P-BED-A:2 | third_party_listing | OWNER-A | 3P-BED-A | 3.32 | 0.732 |
| owned_heavy | __mepo_synthetic_asset__:3P-BED-A:3 | third_party_listing | OWNER-A | 3P-BED-A | 3.20 | 0.692 |
| owned_heavy | __mepo_synthetic_asset__:3P-VENT-A:1 | third_party_listing | OWNER-A | 3P-VENT-A | 4.89 | 0.717 |
| owned_heavy | __mepo_synthetic_asset__:3P-VENT-B:1 | third_party_listing | OWNER-B | 3P-VENT-B | 4.40 | 0.640 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:1 | owned_listing | — | OWN-BED-01 | 3.54 | 0.749 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:2 | owned_listing | — | OWN-BED-01 | 3.37 | 0.720 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:3 | owned_listing | — | OWN-BED-01 | 3.06 | 0.707 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:4 | owned_listing | — | OWN-BED-01 | 3.16 | 0.669 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:5 | owned_listing | — | OWN-BED-01 | 2.95 | 0.638 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:6 | owned_listing | — | OWN-BED-01 | 2.83 | 0.615 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:1 | owned_listing | — | OWN-VENT-01 | 5.13 | 0.768 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:2 | owned_listing | — | OWN-VENT-01 | 4.94 | 0.748 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:3 | owned_listing | — | OWN-VENT-01 | 4.99 | 0.731 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:4 | owned_listing | — | OWN-VENT-01 | 4.86 | 0.718 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:5 | owned_listing | — | OWN-VENT-01 | 4.63 | 0.688 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:1 | third_party_listing | OWNER-A | 3P-BED-A | 2.07 | 0.462 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:2 | third_party_listing | OWNER-A | 3P-BED-A | 2.01 | 0.435 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:3 | third_party_listing | OWNER-A | 3P-BED-A | 1.79 | 0.388 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:4 | third_party_listing | OWNER-A | 3P-BED-A | 1.49 | 0.313 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:5 | third_party_listing | OWNER-A | 3P-BED-A | 1.34 | 0.279 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-A:1 | third_party_listing | OWNER-A | 3P-VENT-A | 3.12 | 0.451 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-A:2 | third_party_listing | OWNER-A | 3P-VENT-A | 2.86 | 0.432 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-A:3 | third_party_listing | OWNER-A | 3P-VENT-A | 2.53 | 0.375 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-B:1 | third_party_listing | OWNER-B | 3P-VENT-B | 3.77 | 0.541 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-B:2 | third_party_listing | OWNER-B | 3P-VENT-B | 3.42 | 0.534 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-B:3 | third_party_listing | OWNER-B | 3P-VENT-B | 3.30 | 0.472 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-BED-01:1 | owned_listing | — | OWN-BED-01 | 3.67 | 0.796 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-BED-01:2 | owned_listing | — | OWN-BED-01 | 3.62 | 0.775 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-BED-01:3 | owned_listing | — | OWN-BED-01 | 3.30 | 0.751 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-VENT-01:1 | owned_listing | — | OWN-VENT-01 | 5.31 | 0.807 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-VENT-01:2 | owned_listing | — | OWN-VENT-01 | 5.36 | 0.774 |

## Accounting and interpretation boundary

Per-rental contribution follows the management contribution formula, but excludes purchase capex, owned fixed-cost carry, taxes, financing, refunds, deposits, working capital and full settlement timing. It is not NPV or a complete profit statement.
Per-Listing utilization denominators overlap when the same physical asset is exposed through multiple Listings. System-wide rental_asset_utilization instead uses unique physical assets only; do not sum per-Listing utilization.
The hourly and weekday multipliers in this demo are synthetic assumptions. Real profiles must be estimated from time-stamped request data with sufficient coverage and a documented timezone/calendar anchor.
Do not infer that owned-heavy sourcing is economically superior from this demo: added owned capacity has no acquisition capex or fixed ownership carry in this simulator.
Policy changes only alter represented capacities; customer selection probabilities remain fixed and the simulator never switches a request to another Listing.

## Interpretation notes

- Demand arrivals use a piecewise-constant hourly/weekday Poisson profile; temporal correlation and burst clustering are not modelled.
- Customer choice is a reduced-form probability over pre-specified listings; the model does not reconstruct unshown alternatives.
- Cross-listing physical-asset identity and owner-wide capacity are enforced, but asset transfers between locations and listing eligibility changes are not modelled.
- Owner capacity is a fixed concurrent-unit ceiling across the owner's third-party listings; owners do not strategically reprice or learn.
- Delivery delay is sampled exogenously; road routing, vehicle schedules and time-dependent traffic are not simulated.
- Rental duration is sampled from a lognormal distribution; this is a modelling choice, not automatically implied by Kaplan-Meier estimates.
- Contribution uses the management-accounting unit formula; taxes, refunds, deposits, working capital and full cash settlement are excluded.
- This is an analytical simulator, not a live reservation, payment, owner-contact or dispatch system.
