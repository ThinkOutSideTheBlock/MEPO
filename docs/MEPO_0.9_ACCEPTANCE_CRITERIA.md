# MEPO 0.9 Acceptance Criteria

1. Input contracts reject probability mass mismatch, orphan listings, channel/owner mismatch, missing supplier policies, invalid triangular parameters and invalid capacity values.
2. Identical scenario + seed + replication count produces byte-equivalent JSON model output.
3. The outside option creates no supplier offer and no delivery.
4. A selected listing is never substituted when unavailable.
5. Supplier no-response, rejection, post-acceptance fulfilment failure and owner capacity exhaustion are separately reported.
6. Customer cancellations before response withdraw the offer and are excluded from resolved-offer response rate.
7. Offers and accepted deliveries unresolved at the horizon are counted as pending, not as failures.
8. Owned and third-party physical capacity pools are respected over rental, extension, cleaning and maintenance intervals.
9. Active rentals at horizon are right-censored for observed occupancy/duration metrics.
10. Policy comparison shares arrivals/request-level random marks when arrival process and horizon match.
11. Per-replication metrics are finite; zero-arrival and zero-capacity inputs do not divide by zero.
12. Report includes seed, provenance, input hash, replication KPIs, empirical quantiles and explicit limitations.
13. Event log capture is restricted to a single replication to avoid uncontrolled output size.
14. All new tests pass, legacy test suite remains green, synthetic demo reproduces, and package/JSON Schema export succeeds.
