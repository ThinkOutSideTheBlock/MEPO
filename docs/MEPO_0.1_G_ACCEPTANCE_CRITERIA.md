# MEPO 0.1-G Acceptance Criteria

**Milestone:** Mathematical Integrity & Data Contracts  
**Scope:** validation and research-kernel boundaries only; no new optimization model.

| ID | Acceptance criterion | Evidence | Status |
|---|---|---|---|
| G-01 | Numeric model inputs reject NaN and ±Inf. | `tests/test_0_1_g_contracts.py`; Pydantic finite fields and config walk | PASS |
| G-02 | Service time, costs, buffers and capacities enforce domain signs. | Routing, booking, finance and task validators | PASS |
| G-03 | Time windows and periods are ordered. | `RouteTaskInput`, `VehicleInput`, `RentalTaskInput`, `BookingCalendarRecord` | PASS |
| G-04 | Rental/calendar status is mandatory; missing status never defaults to confirmed. | `RentalTaskInput`, `BookingCalendarRecord`, task generation and booking checks | PASS |
| G-05 | Financial policy values not implemented by arithmetic fail validation. | `FinancialPolicy` enum/forbid schema | PASS |
| G-06 | Delivery fee `gross_principal` and `net_pass_through` produce different classifications. | `test_delivery_fee_treatment_changes_financial_classification_not_hidden_label` | PASS |
| G-07 | Model outputs expose `optimality_scope`, assumptions and limitations. | `RouteSolution`, quote, finance, booking metadata | PASS |
| G-08 | Scenario config rejects non-finite and invalid core parameters. | `validate_scenario_config` adversarial tests | PASS |
| G-09 | Rate card monotonicity is tested for every configured category/region and day 1–60. | Test sweep in `test_0_1_g_contracts.py` and existing price tests | PASS |
| G-10 | Booking workflow demonstration is outside the analytical `mepo` package. | `examples/booking_workflow_scenario.py`; updated demo/tests imports | PASS |
| G-11 | Editable package install succeeds in the available controlled Python environment; both pytest entry points pass. | `pyproject.toml`, `constraints.txt`, install log and test output | PASS (isolated network-enabled venv not verified; DNS unavailable) |
| G-12 | Current routing model has a hand-calculated toy case and independent exhaustive oracle. | `test_hand_calculated_two_stop_route_cost_and_provenance`; 8-case column-set oracle | PASS |
| G-13 | Boolean values are rejected as numeric model inputs. | Pydantic numeric contracts and config validators | PASS |
| G-14 | Financial cost/fee inputs must be explicit; missing values cannot silently become zero. | `FinancialInput` required fields and missing-cost adversarial test | PASS |
| G-15 | Run metadata contains deterministic input/config hashes without duplicating raw inputs in routing diagnostics. | `stable_payload_hash`; routing provenance tests | PASS |
| G-16 | Provisional booking-calendar states require expiry and an evaluation clock; expired holds do not block feasibility. | `BookingCalendarRecord` and booking feasibility tests | PASS |
| G-17 | `temporary_hold_minutes` is a finite positive integer; booleans, non-finite values, zero, negatives and fractions are rejected. | `test_config_rejects_invalid_temporary_hold_minutes` | PASS |

## Explicit boundary

G-01–G-17 do not certify production payment, database concurrency, customer delivery commitments, accounting treatment under IFRS/GAAP, or investment economics. Those are outside this research milestone. A fully isolated dependency installation still requires a network-enabled environment; the current execution sandbox could not resolve package-index DNS.
