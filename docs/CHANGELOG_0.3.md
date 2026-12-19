# Changelog — MEPO 0.3.0

## Added

- Deterministic multi-segment owned-asset portfolio NPV model in `mepo.economics.portfolio`.
- Integer purchase decisions by category/location segment, with procurement lead time, capital budget, useful-life coverage and horizon residual-value assumptions.
- Separate owned-listing and third-party-listing demand cohorts consistent with the listing-based business model.
- Per-rental contribution calculation: owned rental revenue versus percentage commission on independent-owner asking prices.
- Owned fleet daily capacity with maintenance blocks and post-return asset-release/turnaround timing.
- Exogenous third-party capacity envelope by day and segment.
- No-new-purchase baseline, incremental NPV from purchases and segment-level NPV decomposition.
- Event-level cash-flow ledger with reconciliation to objective NPV.
- One-factor sensitivity utility and synthetic sensitivity report.
- Pydantic scenario/result models and JSON Schemas.
- Real-data collection templates and guide.
- Hand-calculated and eight-case exhaustive-oracle tests for the portfolio model.

## Fixed assumptions in 0.3.0

- Supplier asking prices and third-party capacities are exogenous.
- Customer demand is pre-split by the listing channel selected/forecast by customers; no channel substitution is permitted.
- New assets are purchased at time zero and become available after procurement lead time.
- Transaction cash flows occur at cohort start day; daily carrying costs occur at day start; terminal residual value is received at horizon end.
- NPV is pre-tax, unlevered, nominal management cash flow before working capital; debt, taxes, inflation/escalation and intra-rental cash timing are excluded.

## Not included

- No customer/supplier marketplace, booking, payment or dispatch product.
- No customer-choice estimation or supplier strategic-response model.
- No supplier-capacity purchase/guarantee decision.
- No multi-period purchase timing, replacement, stochastic returns, robust optimization or game-theoretic equilibrium.

## Evidence note

All 0.3 toy inputs are synthetic. Solver optimality applies only to the deterministic MILP with fixed channel demand, prices, capacity and cost inputs. It is not a real-market profit guarantee.


## 0.3.1 hardening update

- Fixed default commission sensitivity so a base-case sensitivity run preserves each segment's independently configured commission rate.
- Made explicit global commission-rate shocks visibly distinct from segment-specific base-rate runs.
- Added regression coverage for mixed segment commission rates.
- Added a hand-calculated two-segment shared-capital-budget test.
- Added a no-cross-channel-substitution test for listing-based demand.
- Updated package/model version metadata to 0.3.1.
- Added a reproducible 0.3 validation report and a decision-readiness audit.

This release does not add a new economic decision variable or change the 0.3.0 MILP formulation. The portfolio model remains deterministic and conditional on fixed channel-level demand, owner prices and third-party capacity.
