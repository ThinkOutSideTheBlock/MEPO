# MEPO 0.1-F — Audit Acceptance Criteria

**Purpose:** trace each finding from the two DeepSeek audit rounds and the source-level adjudication to a reproducible test or an explicit limitation.

Status labels: `PASS` means a test or implementation evidence is present in this research prototype; `PARTIAL` means some evidence exists but a stated limitation remains; `OPEN` means a business decision or additional proof is outstanding; `OUT OF SCOPE` means deliberately not implemented in 0.1-F.

| AC | Acceptance criterion | Status | Evidence / limitation |
|---|---|---|---|
| AC-01 | 3P owner asking price is immutable during quoting and finance calculation. | PASS | `tests/test_booking_finance.py::test_third_party_quote_does_not_mutate_owner_price`; quote reads owner-set value. |
| AC-02 | Customer-selected asset ID is not silently substituted. | PASS | `tests/test_booking_workflow.py::test_selected_asset_id_is_immutable_through_workflow`; request and booking retain same ID. |
| AC-03 | 3P booking requiring owner confirmation cannot proceed before owner acceptance. | PASS | Workflow distinguishes `owner_pending` and `owner_accepted`. |
| AC-04 | Unconfirmed or unpaid requests generate no committed logistics tasks. | PASS | `to_confirmed_rental` rejects non-confirmed state; terminal paths clear task flag. |
| AC-05 | Confirmed bookings generate the correct delivery and return task pairs on their planning dates. | PASS | `run_demo.py` end-to-end examples and `tests/test_booking_workflow.py`. |
| AC-06 | Delivery and return pairs have distinct IDs and are constrained only within their own planning day. | PASS | `tests/test_routing.py` pair assertions; task generator constructs `-DELIVERY` and `-RETURN` pairs independently. |
| AC-07 | Vehicle load is updated at each stop with signed deltas and remains within capacity. | PASS | `mepo/operations/routing.py`; `tests/test_routing.py` sequential-pair capacity counterexample. |
| AC-08 | Route starts/ends at depot; distance includes return; paid elapsed time includes travel, service, waiting and return. | PASS | `tests/test_routing.py`; `docs/ROUTING_MODEL_AND_DOMINANCE.md`; paid-shift assumption is shift-start to depot return. |
| AC-09 | DP + set-partitioning objective matches an independent exhaustive solution on small instances. | PASS WITH SCOPE | Eight cases in `tests/test_route_exhaustive_oracle.py`; applies only to current deterministic homogeneous single-depot formulation. |
| AC-10 | Both `pytest -q` and `python -m pytest -q` pass after editable install. | PASS IN ACTIVE ENVIRONMENT | Both invocations pass in recorded environment; fully isolated clean-venv installation remains unverified because build dependencies could not be fetched in the network-restricted environment. |
| AC-11 | Owned total rental price does not decrease with longer duration. | PASS | `validate_owned_rate_card`; tested for 1–60 days, all configured categories and regions. |
| AC-12 | Outputs distinguish management contribution from external revenue recognition; deposits are excluded. | PASS | `financial_output_schema.json`; output metadata; explicitly not IFRS/GAAP conclusions. |
| AC-13 | No owned-asset NPV/ROI or valid 1P-vs-3P economic comparison without lifecycle inputs. | PASS | `economic_comparison_valid=false`; lifecycle inputs null/TBD; illustrative contributions carry warning. |
| AC-14 | Both pre-start and post-rental buffers are specified, with defaults. | PASS / BUSINESS SIGN-OFF OPEN | `pre_start_buffer_hours` and `prep_buffer_hours` are separate; current synthetic pre-start default is 0 and requires owner sign-off before production use. |
| AC-15 | Financial output includes commission, delivery, deposit, refund, tax, chargeback and contribution-treatment metadata. | PASS | `financial_output_schema.json` and `config/scenario.json`; synthetic defaults are echoed in outputs. |
| AC-16 | Total price is non-decreasing and average daily rate non-increasing over configured duration range. | PASS | Marginal-tier pricing and config validation for 1–60 days across all configured categories/regions. |
| AC-17 | At least eight exhaustive-oracle routing instances pass and dominance assumptions are documented. | PASS WITH SCOPE | Eight parameterized cases; the dominance argument is conditional on static deterministic travel, free waiting, fixed service, linear paid-shift cost, additive fixed load, no reloading. |
| AC-18 | `payment_failed`, `owner_rejected`, `hold_expired`, and `cancelled` are terminal, release hold and create no tasks. | PASS | `tests/test_booking_workflow.py`; in-memory prototype only. |
| AC-19 | Editable install and both pytest commands work; versions are recorded. | PARTIAL | `pyproject.toml`, `constraints.txt`, and environment record exist; active environment passes. Fully isolated fresh-venv install not verified offline. |
| AC-20 | Payment processor fee rate/base are consistent for 1P and 3P unless explicitly configured otherwise. | PASS | Same synthetic 0.8% rate and rental-plus-delivery base in config; regression test. |
| AC-21 | Owned instant-bookable request has a path through payment authorization to confirmation and task generation. | PASS | REQ-001 demo + workflow test. |
| AC-22 | Every generated logistics task has signed `load_delta`; old conservative-total-load mode is retired. | PASS | Task generator emits `load_units` and signed `load_delta`; generator regression test verifies regenerated data. |

## Material limitations that remain

1. **F-03 is not a universal proof.** Eight small exhaustive-oracle cases support the current DP dominance implementation under written assumptions; they do not prove all possible route instances or future extensions. Zero MILP gap is only over DP-generated columns.
2. **Booking feasibility currently uses direct-travel estimate as a lower-bound hint.** Fleet-wide routing is generated and evaluated in the logistics stage; the prototype is not a production atomic capacity reservation system. Do not promise live customer delivery windows solely from the current research demo.
3. **Financial treatment is management accounting for a synthetic scenario.** The delivery-fee principal/agent classification, tax/refund/chargeback defaults and commission contract must be decided by the actual business and accounting/legal advisers.
4. **Owned-asset lifecycle economics remain unknown.** No investment or fleet-sizing conclusion is justified until acquisition cost, useful life, residual value, financing/discount rate, maintenance, insurance, repairs, downtime and replacement assumptions are supplied.
5. **Production concurrency, payment/payout, refund and cancellation integration are out of scope.** The in-memory state machine is a prototype, not a transactional booking backend.
6. **Synthetic capacity units are modeling inputs.** `vehicle_load_units` is a synthetic physical vehicle-capacity demand; it must be calibrated from dimensions, weight, handling constraints or vehicle-specific fit in a real deployment.
