# MEPO 0.1-F Implementation Notes

## Implemented and tested

- Separate first-party and third-party asset handling.
- Third-party owner price is read-only in quote generation; platform does not mutate it.
- Percentage commission based on equipment-rental amount.
- Platform-owned marginal-tier rate card, fail-fast validated for total-price monotonicity, non-increasing average daily price and non-increasing marginal band multipliers.
- Booking feasibility hard gates and half-open availability intervals.
- Separate `pre_start_buffer_hours` and `prep_buffer_hours` (post-rental); current synthetic pre-start default is explicitly zero.
- In-memory booking workflow with temporary hold, 3P owner confirmation, payment authorization, terminal rejection/failure/expiry/cancellation, and confirmed-only task generation.
- End-to-end demo for REQ-001 (owned instant booking) and REQ-003 (third-party owner confirmation).
- Daily task generation from confirmed booking records for rental start and end dates.
- Signed task `load_delta` and stop-level vehicle capacity feasibility.
- Deterministic single-day VRPTW for identical vehicles, with DP route generation and set-partitioning MILP.
- Eight small exhaustive-oracle instances; production objective matches exhaustive objective in all eight tests.
- Financial output metadata, deposit exclusion, explicit management-contribution classification, and a consistent synthetic payment-processing rate/base across 1P/3P examples.
- Invalid owned-vs-third-party economic comparison explicitly flagged; owned lifecycle inputs remain null/TBD.
- `pyproject.toml`, `constraints.txt`, editable package install and both `pytest -q` invocation styles.

## Important limitations

1. The booking state machine is in-memory only. Production requires database transactions, concurrency-safe holds, idempotent events, payment/payout integration and expiry workers.
2. The 20 sample booking requests are evaluated by the booking-feasibility engine. The legacy `confirmed_rentals.csv` is a separate regression fixture. The demo also exercises two explicit request-to-confirmed-to-task end-to-end examples.
3. Multi-day logistics are solved one planning date at a time; the project does not jointly optimize the entire rental period or use a rolling-horizon controller.
4. Vehicles must be identical. Heterogeneous capacity/cost, driver skills and multiple depots are not supported.
5. Mid-route depot reload is not supported. Routes start and end at one common depot.
6. Euclidean travel distance is synthetic. Production must consume a road-network travel-time/distance matrix.
7. DP dominance has explicit assumptions and eight small exhaustive-oracle checks, but no universal proof for all future extensions. Zero MILP gap applies only to generated DP route columns.
8. The driver cost assumption pays from shift start until depot return, including service and waiting. A dispatch-to-return pay model would change the objective and requires revalidation.
9. Delivery-fee collection remains a configurable business rule; the financial output pins the current synthetic management-accounting treatment but does not determine external principal-agent accounting.
10. Owned-asset NPV/ROI is unavailable until acquisition/lease cost, life, residual value, financing rate, annual maintenance, insurance, repair, downtime and replacement assumptions are provided.
11. No demand forecast, supplier response model, customer choice estimation, Game Theory equilibrium, auction, stochastic optimization or ML/RL is calibrated in 0.1-F.
12. All medical-device verification, service, cleaning, inspection and release rules must be defined by appropriate operational/technical processes. MEPO does not make clinical decisions.

## Next milestone

Use representative anonymized operational records for historical replay and shadow-mode assessment. Then extend the model in this order:

1. Multi-day rolling-horizon asset and driver scheduling, including early return and extension handling.
2. Full lifecycle costing for platform-owned inventory.
3. Empirical demand, rental-duration, cancellation, delay and supplier-response calibration.
4. Discrete-event Digital Twin and controlled policy comparison.
5. Only after calibration, commission participation models, customer-choice estimation and marketplace game-theory analysis.
