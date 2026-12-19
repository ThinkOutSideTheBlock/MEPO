# MEPO 0.3.0 — Deterministic Asset Portfolio Economics & Sourcing Model

**Status:** Implemented research model; 0.3.1 implementation hardening and synthetic benchmark validation completed.  
**Model:** `mepo.economics.portfolio.solve_asset_portfolio`  
**Decision class:** deterministic mixed-integer linear optimization (MILP)  
**Currency in the current fixtures:** Toman  
**Planning granularity:** day  
**NPV basis:** pre-tax, unlevered nominal management cash-flow NPV before working capital

**Implementation note:** The mathematical formulation introduced in 0.3.0 remains unchanged in 0.3.1. The 0.3.1 update fixes default commission-sensitivity handling and adds regression tests for mixed segment commission rates and a shared multi-segment capital budget.

## 1. Decision problem

The model estimates the economically supportable mix of platform-owned equipment and capacity supplied through independent owners. It chooses how many new owned units to acquire, subject to a capital budget, and how much of forecast rental demand can be supported under the available capacity.

This is a **strategic portfolio-planning model**, not a marketplace implementation, booking workflow, payment service, or dispatch application.

The represented business rules are:

1. An independent owner sets the equipment rental asking price. The platform does not change it.
2. The platform earns a percentage commission on the equipment rental amount for a third-party listing.
3. The platform sets the rental price for its own equipment; that full rental amount is platform rental revenue.
4. Customers choose listings. Demand is therefore supplied to the model already split into `owned_listing` and `third_party_listing` cohorts. The optimizer does not move an individual customer from one listing or channel to another.
5. The platform controls logistics analytically. Per-rental delivery and collection costs are supplied as model inputs; route optimization is a separate MEPO model.

## 2. Scope and interpretation

The 0.3.0 model answers:

> Given a deterministic forecast of demand by listing channel, posted rental prices, supplier capacity, owned fleet, purchase costs, asset life, carrying costs, turnaround availability, and a capital budget, what new owned fleet size maximizes the platform's discounted cash NPV over the planning horizon?

It also reports the contribution and fulfilment consequences of the supplied third-party capacity.

The model does **not** make a transactional assignment between customer and asset. `accepted_units` are aggregate planning quantities within a forecast demand cohort. They do not authorize a booking or imply that the platform can override a customer's selected listing.

The model is an investment-planning aid, not a profit guarantee. A positive incremental NPV means a purchase improves the modelled result relative to the no-new-purchase baseline under the exact supplied demand, channel split, costs, prices, capacity and cash-timing assumptions. It does not show that those inputs will occur in the real business.

## 3. Sets and indices

| Symbol | Code concept | Meaning |
|---|---|---|
| `S` | `segments` | Equipment-category/location segments; e.g. bilirubin devices in Central |
| `K` | `demand_cohorts` | Homogeneous demand cohorts with the same segment, channel, rental dates, price and unit costs |
| `D` | `1..H` | Daily planning horizon |
| `channel(k)` | `channel` | `owned_listing` or `third_party_listing` |

A segment should represent a pool of sufficiently interchangeable units. Do not combine medically or operationally incompatible models into one segment merely because their names are similar.

## 4. Input parameters

### 4.1 Segment-level parameters

| Symbol | Field | Units / meaning |
|---|---|---|
| `N0_s` | `initial_owned_units` | Existing owned assets available at day 1; acquisition cost is sunk |
| `B_s` | `max_new_purchase_units` | Upper bound on new units considered |
| `C_s` | `acquisition_cost_per_unit_toman` | One-time time-zero purchase and initial setup cash cost per unit |
| `L_s` | `purchase_lead_days` | New assets are available from the beginning of day `L_s + 1` |
| `Life_s` | `useful_life_days` | Must cover the modeled period after procurement arrival |
| `S_s` | `terminal_residual_value_per_new_unit_toman` | Cash resale/salvage assumption at horizon end for each newly purchased unit |
| `h_s` | `fixed_owned_cost_per_unit_per_day_toman` | Daily carrying cost for owned units, rented or idle |
| `M_s,d` | `maintenance_unavailable_owned_units_by_day[d]` | Exogenous owned units unavailable on day `d` |
| `Q3P_s,d` | `third_party_capacity_by_day[d]` | Aggregate net available independent-owner capacity on day `d` |
| `tau_s` | `commission_rate` | Platform percentage commission for third-party rental value |

`fixed_owned_cost_per_unit_per_day_toman` should contain future avoidable carrying costs such as storage, insurance and scheduled ownership-level maintenance. It must not include acquisition cost or per-rental cleaning if those are entered elsewhere.

`maintenance_unavailable_owned_units_by_day` is a capacity block, not a maintenance scheduling decision. The model assumes the corresponding maintenance expenditure is already represented in fixed or per-rental cost inputs.

### 4.2 Demand-cohort parameters

| Field | Meaning |
|---|---|
| `cohort_id` | Unique identifier |
| `segment_id` | Segment to which demand belongs |
| `channel` | `owned_listing` or `third_party_listing`; fixed input, not a decision |
| `demand_units` | Forecast integer number of requested rentals in the cohort |
| `start_day` | First day of the rental occupancy interval |
| `return_day_exclusive` | Customer return day; rental interval is `[start_day, return_day_exclusive)` |
| `asset_release_day_exclusive` | Day the unit is ready for another rental after return, cleaning/inspection and any operational buffer; physical capacity is occupied on `[start_day, asset_release_day_exclusive)` |
| `rental_amount_per_unit_toman` | Full rental amount for one complete rental: platform rate-card quote for owned listings, owner-posted asking price for 3P listings |
| `delivery_fee_collected_per_unit_toman` | Cash collected for platform-controlled delivery/collection services |
| `logistics_cost_per_unit_toman` | Expected platform cost for the complete delivery + collection cycle |
| `platform_service_cost_per_unit_toman` | Per-rental cleaning/inspection/support/verification cost borne by platform, as appropriate to the channel |
| `expected_risk_cost_per_unit_toman` | Expected damage, loss, rework or service-failure cost per completed rental |
| `minimum_fulfilment_rate` | Optional hard lower bound for the cohort's fulfilled share; zero means no minimum imposed |

The input rental amount is a **whole-rental amount**, not a daily rate. The owned rate-card calculation is performed upstream; the 3P price is read from the owner listing and is not optimized by MEPO.

`demand_units` and all capacity quantities are integer asset/rental counts for one homogeneous segment. `route_load_units` from the separate routing model is not used in this portfolio model. Monetary inputs are Toman; period fields are integer day indices. `asset_release_day_exclusive` must include the complete turnaround required before the asset is rentable again.

## 5. Decision variables

For each cohort `k`:

\[
 x_k \in \mathbb{Z}_{\ge 0}
\]

`x_k` is the aggregate number of forecast rentals in cohort `k` supported by the portfolio plan.

For each segment `s`:

\[
 b_s \in \mathbb{Z}_{\ge 0}
\]

`b_s` is the number of new owned assets purchased at time zero. All new units for a segment share the specified procurement lead time, acquisition cost, useful life and horizon residual-value assumption.

The model does not choose supplier prices, customer listing choices, third-party capacity or a live asset assignment.

## 6. Per-rental platform contribution

Let:

- `P_k` be the full rental amount per unit;
- `F_k` be delivery-fee cash collected;
- `L_k` be complete logistics cost;
- `v_k` be per-rental platform service cost;
- `r_k` be expected risk cost;
- `phi` be the payment processor fee rate;
- `tau_s` be the segment commission rate.

The payment processor fee base is assumed to be `P_k + F_k`; refundable deposits are excluded.

### 6.1 Platform-owned listing

\[
 m_k^{1P} = P_k + F_k - L_k - \phi(P_k+F_k) - v_k - r_k
\]

The full equipment rental amount is platform rental revenue. No commission is applied to the platform's own asset.

### 6.2 Independent-owner listing

\[
 m_k^{3P} = \tau_s P_k + F_k - L_k - \phi(P_k+F_k) - v_k - r_k
\]

The owner receives:

\[
 SupplierRemittance_k=(1-\tau_s)P_k
\]

The owner's full posted rental value is third-party GMV, but it is not platform rental revenue. The platform's rental-side economic income is the commission. Supplier remittance is shown in the gross cash ledger and is not double-counted as a platform expense when the net commission is already used.

`delivery_fee_treatment` controls the management-reporting presentation of delivery fees (`gross_principal` versus `net_pass_through`). It does **not** change the underlying cash NPV: cash collected minus actual logistics cash cost is included once. The result is a management-cash measure, not an IFRS/GAAP revenue-recognition opinion.

## 7. Objective: maximize discounted platform NPV

Days are indexed `d = 1,...,H`. The annual effective discount rate `r_a` is applied to nominal Toman cash flows using:

\[
\delta_d=(1+r_a)^{-(d-1)/365}
\]

for day-start operating cash flows, and:

\[
\delta_H^{terminal}=(1+r_a)^{-H/365}
\]

for terminal residual value received at the end of the horizon.

The objective is:

\[
\begin{aligned}
\max NPV ={}& \sum_{k\in K} \delta_{s_k}m_kx_k \\
&-\sum_{s\in S}\sum_{d=1}^{H}\delta_d h_s
  \left(N0_s+b_s\mathbf{1}[d>L_s]\right)\\
&-\sum_{s\in S}C_sb_s
+\delta_H^{terminal}\sum_{s\in S}S_sb_s.
\end{aligned}
\]

The annual discount rate represents the time value / required return for the chosen nominal cash-flow basis. The reported NPV is **pre-tax and unlevered**: taxes, debt drawdowns, interest payments, working capital and financing structure are excluded. Do not add a separate financing-interest charge for the same capital if that would double-count the cost of capital. Depreciation is not subtracted in the NPV objective: acquisition cash outflow and terminal resale value are already modeled. Accounting depreciation can be reported separately if required.

Existing owned-asset acquisition costs are treated as sunk and excluded from this incremental purchase decision. Their future carrying costs remain included. The model does not assign a terminal resale value to the existing fleet in 0.3.0.

### 7.1 Cash-flow timing convention

For this first deterministic version, all per-rental cash receipts and associated costs (rental receipt, commission, supplier remittance, delivery-fee collection, payment fee, logistics, service and expected-risk cost) are placed at the cohort start day. Purchase capex is placed at time zero, daily owned-asset carrying costs are placed at each day start from asset availability, and terminal residual value is placed at the end of the horizon. This is a simplifying timing convention, not a claim that the real payment processor, supplier settlement, delivery, pickup and service cash flows occur simultaneously. A real investment analysis must either justify this convention for its horizon or extend the model to dated cash-flow components.

All amounts are constant nominal Toman across the horizon. The model does not escalate rent, supplier prices, costs or residual values for inflation. The annual discount rate must therefore be consistent with this simplified nominal cash-flow basis.

## 8. Constraints

### 8.1 Demand bounds and optional service floors

\[
\lceil q_k^{min}D_k\rceil \le x_k \le D_k,\qquad x_k\in\mathbb Z
\]

If a service floor is infeasible under available capacity, the model reports infeasibility rather than silently relaxing the target.

### 8.2 Owned-asset capacity, including turnaround

For every segment `s` and day `d`:

\[
\sum_{k:\,segment(k)=s,\ channel(k)=1P,\ s_k\le d<a_k}x_k
\le N0_s+b_s\mathbf 1[d>L_s]-M_{s,d}
\]

where `a_k = asset_release_day_exclusive`. This is the key distinction between the customer's rental end and the date the equipment becomes ready for another rental. Cleaning, inspection and other turnaround time must be reflected in `asset_release_day_exclusive`.

### 8.3 Third-party listing capacity

\[
\sum_{k:\,segment(k)=s,\ channel(k)=3P,\ s_k\le d<a_k}x_k
\le Q3P_{s,d}
\]

Third-party capacity is an exogenous aggregate availability envelope. The framework does not buy these assets or guarantee supplier participation.

### 8.4 Capital budget and purchase bounds

\[
\sum_{s\in S}C_sb_s\le Budget
\]

\[
0\le b_s\le B_s,\qquad b_s\in\mathbb Z
\]

Purchases are made at time zero and become available after the stated lead time. Replacement purchases during the horizon are outside 0.3.0.

### 8.5 Asset life and residual-value safeguards

The input contract requires useful life to cover the modeled period after procurement arrival. The horizon residual value for new purchases cannot exceed their acquisition cost in this conservative first model, preventing an unsupported buy-and-resell arbitrage from driving the solution.

## 9. Baseline comparison and output

The solver runs:

1. the optimized portfolio with purchase variables available;
2. a no-new-purchase baseline with all purchase variables fixed to zero.

It reports:

- optimized total NPV;
- baseline NPV without new purchases;
- incremental NPV attributable to the selected new purchases;
- segment-level NPV, baseline segment NPV and incremental segment NPV;
- recommended new purchase quantity by category/location;
- cohort-level fulfilled and unmet forecast quantities;
- daily owned and third-party capacity usage;
- a cash-flow event ledger that reconciles to the reported NPV;
- solver status, gap, version, assumptions, limitations and input/config hashes.

The segment-level NPV components must sum to the total NPV in 0.3.0 because segments share only the global capital budget; they do not share physical inventory, transfer or operating constraints.

## 10. Decision interpretation

A positive `incremental_npv_from_new_purchases_toman` indicates that the optimizer finds the selected new purchases improve NPV relative to the no-new-purchase baseline **under the supplied scenario**. It is not proof that the real business will earn that amount.

The result is only as credible as:

- the demand forecast and fixed channel split;
- the price actually shown to the customer;
- the supplier-posted price and net third-party capacity;
- the all-in acquisition cost, useful life and residual value;
- asset carrying, maintenance, cleaning, risk and logistics costs;
- the discount rate and cash-flow timing.

Do not treat synthetic values as market estimates. Do not use a model recommendation for actual purchasing until the input dataset has been reconciled to source records and the sensitivity of the result has been reviewed.

## 11. Important assumptions and limitations

- Deterministic forecast; no uncertainty, recourse or risk-aversion term.
- Demand is already divided into owned-listing and third-party-listing cohorts. The model cannot estimate how buying more owned equipment changes customer choice, listing visibility, cannibalization or network effects.
- No cross-channel substitution: a customer cohort selecting a 3P listing is not reassigned to an owned listing, or vice versa.
- Third-party asking prices, commission rates and available supplier capacity are inputs. The platform cannot change owner asking prices in this model.
- No supplier onboarding, incentive, participation or strategic response decision.
- Aggregate by category/location; no asset-level assignment, transfer, multi-depot routing or fleet route optimization.
- Logistics cost is an input per fulfilled rental. It should be sourced from the separate MEPO routing model or actual completed routes, and include both delivery and collection.
- No working-capital timing, borrowing, tax, inflation escalation, refunds, chargebacks or payment-default model in 0.3.0.
- No asset replacement or purchase timing choice after time zero.
- Existing fleet historical acquisition cost and terminal residual value are excluded from this incremental purchase decision.
- Maintenance downtime is supplied as a known daily capacity block, not optimized.
- An `optimal` solver result proves optimality only for this deterministic MILP and its fixed input assumptions.

## 12. Sensitivity analysis

`build_asset_portfolio_sensitivity` runs one-factor-at-a-time scenario shocks for:

- demand volume (integer cohort demand is rounded half-up);
- owned-asset acquisition cost;
- third-party owner-posted rental price (a scenario shock to an exogenous owner price, not a platform price decision);
- per-rental logistics cost;
- commission rate (absolute values);
- annual discount rate (absolute values).

If `commission_rate_values` is omitted, the baseline sensitivity row preserves each segment's own configured commission rate. If explicit values are supplied, each value is interpreted as a global uniform commission-rate shock applied to every segment. The output echoes `commission_rates_by_segment` so this policy is auditable.

A sensitivity row is conditional on the same fixed channel split and supplier-capacity schedule. It does not estimate probability, customer substitution, owner response or correlation between shocks. Acquisition-cost shocks hold the terminal residual value fixed; this is intentionally a one-factor sensitivity, not a full inflation/resale scenario. For a real decision, use coherent joint scenarios as well as one-factor sensitivities.

## 13. Decision rule for real-business use

Treat the model output as a candidate investment screen, not an automatic purchase instruction. Before making a purchase recommendation:

1. reconcile demand cohorts with source data, including lost requests during stockouts;
2. validate channel selection from observed customer behaviour, not assumptions that all total-category demand belongs to owned listings;
3. reconcile 3P capacity after supplier commitments and verify the actual owner-posted price;
4. reconcile acquisition/setup quotes and useful-life/residual-value assumptions;
5. attribute all avoidable costs without double-counting fixed carrying cost, per-rental service cost, logistics or repair risk;
6. test low/base/high and adverse joint scenarios;
7. report optimized NPV, no-buy baseline, incremental purchase NPV, capex, unserved demand and key binding capacity days;
8. only call the result an empirical business estimate when the inputs are observed or calibrated and the data provenance is reported.

A model can return `optimal` and still recommend a bad real-world purchase if the demand, price, capacity or cost assumptions are biased. Forecast quality and decision quality are separate from mathematical optimality.

## 14. Reproducibility

```bash
python -m examples.portfolio.build_toy_scenario
python -m examples.portfolio.run_toy_portfolio
python -m examples.portfolio.run_toy_sensitivity
python -m pytest -q
pytest -q
```

The toy scenario is synthetic and designed to demonstrate the model mechanics, not to recommend purchasing a bilirubin device or any other asset.
