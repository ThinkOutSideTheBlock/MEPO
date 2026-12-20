# MEPO 0.10 Acceptance Criteria

1. Time profiles reject lengths other than 24 hourly and seven weekday values.
2. Hourly and weekday multipliers must be non-negative and mean-normalized to 1.
3. All segments in one scenario must use the same calendar start weekday.
4. Piecewise-constant non-homogeneous Poisson sampling is reproducible for a fixed seed.
5. Flat all-one profiles preserve `arrivals_per_day` as the expected average rate; non-flat profiles redistribute arrivals by hour/weekday without changing the full-week average.
6. Policy comparisons reject different arrival rates, temporal profiles, start weekday or horizon.
7. Explicit physical asset ID count equals Listing capacity; within-Listing duplicate/blank/padded IDs are rejected.
8. Repeated physical IDs across Listings are accepted only when channel, owner and segment identities match.
9. A shared physical asset cannot be delivered through two Listings while it is rented, cleaned or under maintenance.
10. `unique_physical_assets` and system-wide utilization count physical IDs once, not once per Listing.
11. Per-asset output identifies all Listings exposing each physical unit; per-Listing utilization is documented as non-additive under shared IDs.
12. Owner shared capacity is enforced across all third-party Listings and cannot exceed distinct registered owner assets.
13. Physical asset pool failures and owner-wide capacity failures are separately counted, and their sum equals total third-party capacity failures.
14. Owner shared-capacity utilization remains finite and bounded between zero and one.
15. Reports include hourly and weekday arrival counts and normalized per-period summaries.
16. CSV assembly supports JSON-encoded profile arrays and physical asset ID arrays, plus optional owner shared capacity.
17. JSON Schemas validate all current config/report contracts.
18. Synthetic examples are fully labeled synthetic; no profile or capacity value is represented as observed market evidence.
19. The full legacy test suite remains green; package version, CLI, schemas and synthetic policy comparison reproduce.

20. Reports expose calendar start weekday and exact occurrence counts for all seven weekdays; zero occurrences are distinguishable from observed zero demand.
21. CSV temporal profiles include the observation count/number of occurrences used for each reported period.
22. Synthetic fallback asset IDs use a reserved prefix and are explicitly labelled as synthetic in per-asset and per-listing outputs.
