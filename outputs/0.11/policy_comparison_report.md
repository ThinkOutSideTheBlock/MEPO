# MEPO 0.11 — Synthetic Event Simulation

**Provenance:** fully synthetic software-validation fixture; not observed market evidence.
**Replications:** 100 per policy; identical temporal profiles and request-level random streams.
**Arrival process:** mean-normalized hourly and weekday piecewise-constant Poisson multipliers.
**Capacity:** shared physical asset identities and owner-wide capacity ceiling are enforced.

| Policy | Mean delivered | Fulfilment rate | Contribution (Toman) | Unique-asset utilization | Owner capacity utilization |
|---|---:|---:|---:|---:|---:|
| balanced_base | 51.47 | 0.257 | 61,561,002 | 0.641 | 0.724 |
| owned_heavy | 59.17 | 0.295 | 88,612,978 | 0.719 | 0.723 |
| marketplace_heavy | 47.46 | 0.237 | 47,045,398 | 0.535 | 0.679 |

## Per physical asset results

| Policy | Asset | Channel | Owner | Listings | Deliveries | Mean utilization |
|---|---|---|---|---|---:|---:|
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:1 | third_party_listing | OWNER-A | 3P-BED-A | 2.61 | 0.589 |
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:2 | third_party_listing | OWNER-A | 3P-BED-A | 2.61 | 0.556 |
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:3 | third_party_listing | OWNER-A | 3P-BED-A | 2.36 | 0.493 |
| balanced_base | __mepo_synthetic_asset__:3P-BED-A:4 | third_party_listing | OWNER-A | 3P-BED-A | 1.98 | 0.436 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-A:1 | third_party_listing | OWNER-A | 3P-VENT-A | 3.84 | 0.535 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-A:2 | third_party_listing | OWNER-A | 3P-VENT-A | 3.65 | 0.477 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-B:1 | third_party_listing | OWNER-B | 3P-VENT-B | 4.13 | 0.578 |
| balanced_base | __mepo_synthetic_asset__:3P-VENT-B:2 | third_party_listing | OWNER-B | 3P-VENT-B | 3.98 | 0.536 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:1 | owned_listing | — | OWN-BED-01 | 3.64 | 0.796 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:2 | owned_listing | — | OWN-BED-01 | 3.54 | 0.756 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:3 | owned_listing | — | OWN-BED-01 | 3.40 | 0.739 |
| balanced_base | __mepo_synthetic_asset__:OWN-BED-01:4 | owned_listing | — | OWN-BED-01 | 3.28 | 0.698 |
| balanced_base | __mepo_synthetic_asset__:OWN-VENT-01:1 | owned_listing | — | OWN-VENT-01 | 4.19 | 0.824 |
| balanced_base | __mepo_synthetic_asset__:OWN-VENT-01:2 | owned_listing | — | OWN-VENT-01 | 4.10 | 0.811 |
| balanced_base | __mepo_synthetic_asset__:OWN-VENT-01:3 | owned_listing | — | OWN-VENT-01 | 4.16 | 0.793 |
| owned_heavy | __mepo_synthetic_asset__:3P-BED-A:1 | third_party_listing | OWNER-A | 3P-BED-A | 3.45 | 0.766 |
| owned_heavy | __mepo_synthetic_asset__:3P-BED-A:2 | third_party_listing | OWNER-A | 3P-BED-A | 3.29 | 0.724 |
| owned_heavy | __mepo_synthetic_asset__:3P-BED-A:3 | third_party_listing | OWNER-A | 3P-BED-A | 3.24 | 0.692 |
| owned_heavy | __mepo_synthetic_asset__:3P-VENT-A:1 | third_party_listing | OWNER-A | 3P-VENT-A | 5.28 | 0.709 |
| owned_heavy | __mepo_synthetic_asset__:3P-VENT-B:1 | third_party_listing | OWNER-B | 3P-VENT-B | 4.43 | 0.616 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:1 | owned_listing | — | OWN-BED-01 | 3.55 | 0.767 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:2 | owned_listing | — | OWN-BED-01 | 3.30 | 0.726 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:3 | owned_listing | — | OWN-BED-01 | 3.17 | 0.702 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:4 | owned_listing | — | OWN-BED-01 | 3.11 | 0.671 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:5 | owned_listing | — | OWN-BED-01 | 3.06 | 0.641 |
| owned_heavy | __mepo_synthetic_asset__:OWN-BED-01:6 | owned_listing | — | OWN-BED-01 | 2.92 | 0.611 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:1 | owned_listing | — | OWN-VENT-01 | 4.29 | 0.804 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:2 | owned_listing | — | OWN-VENT-01 | 4.10 | 0.793 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:3 | owned_listing | — | OWN-VENT-01 | 4.05 | 0.777 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:4 | owned_listing | — | OWN-VENT-01 | 4.02 | 0.766 |
| owned_heavy | __mepo_synthetic_asset__:OWN-VENT-01:5 | owned_listing | — | OWN-VENT-01 | 3.91 | 0.743 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:1 | third_party_listing | OWNER-A | 3P-BED-A | 2.10 | 0.456 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:2 | third_party_listing | OWNER-A | 3P-BED-A | 1.97 | 0.442 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:3 | third_party_listing | OWNER-A | 3P-BED-A | 1.87 | 0.398 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:4 | third_party_listing | OWNER-A | 3P-BED-A | 1.52 | 0.327 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-BED-A:5 | third_party_listing | OWNER-A | 3P-BED-A | 1.34 | 0.282 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-A:1 | third_party_listing | OWNER-A | 3P-VENT-A | 3.13 | 0.433 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-A:2 | third_party_listing | OWNER-A | 3P-VENT-A | 3.04 | 0.412 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-A:3 | third_party_listing | OWNER-A | 3P-VENT-A | 2.67 | 0.353 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-B:1 | third_party_listing | OWNER-B | 3P-VENT-B | 3.89 | 0.519 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-B:2 | third_party_listing | OWNER-B | 3P-VENT-B | 3.50 | 0.506 |
| marketplace_heavy | __mepo_synthetic_asset__:3P-VENT-B:3 | third_party_listing | OWNER-B | 3P-VENT-B | 3.41 | 0.455 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-BED-01:1 | owned_listing | — | OWN-BED-01 | 3.71 | 0.810 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-BED-01:2 | owned_listing | — | OWN-BED-01 | 3.61 | 0.771 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-BED-01:3 | owned_listing | — | OWN-BED-01 | 3.35 | 0.751 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-VENT-01:1 | owned_listing | — | OWN-VENT-01 | 4.11 | 0.836 |
| marketplace_heavy | __mepo_synthetic_asset__:OWN-VENT-01:2 | owned_listing | — | OWN-VENT-01 | 4.24 | 0.816 |

## Accounting and interpretation boundary

Per-rental contribution follows the management contribution formula, but excludes purchase capex, owned fixed-cost carry, taxes, financing, refunds, deposits, working capital and full settlement timing. It is not NPV or a complete profit statement.
Per-Listing utilization denominators overlap when the same physical asset is exposed through multiple Listings. System-wide rental_asset_utilization instead uses unique physical assets only; do not sum per-Listing utilization.
The hourly and weekday multipliers and the Listing-level KM duration curve in this demo are synthetic assumptions. Real profiles must be estimated from time-stamped request data with sufficient coverage and a documented timezone/calendar anchor.
Do not infer that owned-heavy sourcing is economically superior from this demo: added owned capacity has no acquisition capex or fixed ownership carry in this simulator.
Policy changes only alter represented capacities; customer selection probabilities remain fixed and the simulator never switches a request to another Listing.

## Interpretation notes

- Demand arrivals use a piecewise-constant hourly/weekday Poisson profile; temporal correlation and burst clustering are not modelled.
- Customer choice is a reduced-form probability over pre-specified listings; the model does not reconstruct unshown alternatives.
- Cross-listing physical-asset identity and owner-wide capacity are enforced, but asset transfers between locations and listing eligibility changes are not modelled.
- Owner capacity is a fixed concurrent-unit ceiling across the owner's third-party listings; owners do not strategically reprice or learn.
- Delivery delay is sampled exogenously; road routing, vehicle schedules and time-dependent traffic are not simulated.
- Listings may use a bounded empirical Kaplan-Meier duration curve. Residual survival mass at the observed support is treated as right-censored through the simulation horizon; no tail extrapolation is made.
- Temporal arrival profiles may be calibrated from explicit exposure hours; hour-by-weekday interactions, seasonality and burst arrivals remain outside the current model.
- Service zones are static segment anchors. Cross-zone asset transfers, travel time and rebalancing are not simulated.
- Contribution uses the management-accounting unit formula; taxes, refunds, deposits, working capital and full cash settlement are excluded.
- This is an analytical simulator, not a live reservation, payment, owner-contact or dispatch system.
