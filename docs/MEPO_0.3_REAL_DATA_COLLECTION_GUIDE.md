# MEPO 0.3.0 — Real-Business Data Collection Guide

This guide explains what must be measured before using the portfolio model for actual purchase decisions. The included 90-day example is synthetic; replace every illustrative value with observed or defensibly estimated data.

## A. Segment master data (one row per category/location)

Collect:

- stable `segment_id`, equipment category and service location;
- current owned units that are genuinely serviceable;
- maximum realistic purchase quantity to evaluate;
- supplier quote / acquisition and initial setup cost per unit;
- procurement lead time in calendar days;
- expected useful life in days, supported by maintenance history or vendor information;
- realistic resale / residual value at the end of the planning horizon;
- per-unit-per-day carrying cost (storage, insurance and scheduled ownership-level maintenance);
- actual commission rate for the segment;
- daily count of owned units unavailable due to planned maintenance;
- daily net capacity of third-party listings after current commitments and supplier-side blocks.

Do not use the number of registered suppliers as third-party capacity. Capacity means serviceable equipment listings actually available to customers on that day.

## B. Demand cohort data (one row per homogeneous cohort)

A cohort combines demand requests that share the same:

- segment and customer-selected listing channel;
- start day and customer return day;
- asset release day after cleaning, inspection and other turnaround;
- full rental amount per unit;
- delivery fee collected;
- complete delivery + collection cost;
- per-rental cleaning, inspection, support or verification cost;
- expected risk cost.

`channel` must reflect observed/estimated customer selection: `owned_listing` or `third_party_listing`. It is not a decision variable. If channel shares are guessed, label the data `synthetic` or `mixed`, do not call the result an empirical optimum.

### Critical distinction: customer return versus asset release

- `return_day_exclusive` is when the customer is expected to hand the equipment back.
- `asset_release_day_exclusive` is when the unit is actually ready to be rented again after collection, cleaning, inspection, testing and any required buffer.

The second date controls capacity. Using only customer return dates overstates availability and can create artificial profit.

## C. Cost-attribution rules (avoid double-counting)

| Cost | Enter as | Do not also include in |
|---|---|---|
| Acquisition + initial setup | `acquisition_cost_per_unit_toman` | Daily fixed cost or depreciation inside NPV |
| Storage / insurance / scheduled per-asset upkeep | `fixed_owned_cost_per_unit_per_day_toman` | Per-rental service cost |
| Cleaning / disinfection / inspection after each rental | `platform_service_cost_per_unit_toman` for the relevant cohort | Daily fixed cost |
| Delivery + collection | `logistics_cost_per_unit_toman` | Platform service cost |
| Payment processor fee | Derived from payment fee rate × (rental amount + delivery fee) | Another manual payment-fee deduction |
| Expected damage / loss / repair exposure | `expected_risk_cost_per_unit_toman` | Maintenance cost unless genuinely separate |
| End-of-horizon resale | `terminal_residual_value_per_new_unit_toman` | Negative capex or income during rental periods |

Expected risk cost should be a transparent estimate such as probability of a loss event multiplied by the expected financial impact, not an arbitrary score.

## D. Third-party marketplace inputs

For each segment, collect:

- the supplier's actual asking rental price for each cohort (MEPO does not set it);
- the contractual commission percentage;
- actual net available supplier capacity by day;
- platform payment-processing fee and fee base;
- platform-borne verification, support and risk cost per rental;
- actual owner remittance rule.

Do not infer supplier profit from platform commission data. The owner's underlying acquisition, maintenance and opportunity costs are generally private unless voluntarily supplied.

## E. Owned-asset lifecycle inputs

For each proposed equipment type:

- vendor purchase quotation including delivery, installation and setup;
- useful life and expected replacement date;
- service/calibration schedule and cost;
- insurance and storage;
- repair distribution or observed average repair cost;
- downtime and turnaround history;
- realistic residual sale value at the model horizon;
- daily or per-rental cleaning/disinfection costs;
- cost of capital / annual discount rate consistent with the cash-flow basis.

Do not subtract both full acquisition capex and accounting depreciation in the NPV objective. The current model uses capex plus terminal resale value; depreciation can be a separate accounting report.

## F. Logistics data

`logistics_cost_per_unit_toman` should cover both delivery and collection for one rental. Derive it from actual route costs or MEPO's routing model using the expected origin, destination, equipment handling time, vehicle/fleet rates and return leg. Do not use straight-line map distance as a final business cost without calibration.

If the customer pays a delivery fee, enter the amount actually collected. Gross-versus-net delivery presentation is reported separately; the cash model always includes the fee collected and the logistics cost paid.

## G. Demand data and missing demand

Use both completed and lost/declined demand where possible. If only completed rentals are used, observed volume may understate demand during stockouts. Record:

- date of request / chosen listing;
- category and location;
- selected channel and (where appropriate) selected listing's price;
- requested dates/duration;
- whether the request was fulfilled, lost due to availability, cancelled or declined;
- actual customer return and actual asset-release date.

This 0.3 model assumes the demand split between owned and third-party listings is fixed for the scenario. It does not estimate how more owned listings change customer preference. That requires an empirical customer-choice / demand-estimation step before the model can make causal claims about cannibalization or network effects.

## H. Recommended first live-data experiment

Use one city, one or two equipment categories, and at least 90 days of daily data. Run:

1. no-new-purchase baseline;
2. current observed supplier capacity;
3. owned purchase alternatives under the actual capital budget;
4. low/base/high demand and cost scenarios;
5. a sensitivity sweep for acquisition cost, useful life/residual value, logistics cost and supplier posted prices.

Before a purchase decision, reconcile invoices, owner prices, completed rental receipts, payment fees, delivery/collection costs, cleaning costs, maintenance, repair and actual ready-for-rent times. Report the range of NPV outcomes, not only the base case.

## I. Cash-flow basis and timing

The 0.3 model uses a simplified pre-tax, unlevered nominal cash-flow NPV before working capital. It currently places all per-rental cash receipts and associated costs on the cohort start day, purchase capex at time zero, daily ownership carrying costs at day start, and residual value at horizon end. It excludes tax, debt financing, working capital, inflation/price escalation and intra-rental cash timing.

Before using real data, decide whether this timing approximation is acceptable for the chosen horizon. For longer horizons or material supplier settlement delays, build a dated cash-flow schedule for:

- customer rent and delivery-fee collection;
- payment processor settlement and fees;
- supplier remittance timing;
- delivery and collection contractor payments;
- cleaning, inspection, maintenance and repairs;
- asset acquisition, setup and procurement payments;
- insurance, storage, tax and working-capital movements;
- terminal sale proceeds and disposal costs.

Use a nominal discount rate with nominal cash flows, or a real discount rate with real cash flows. Do not mix the two. Inflation and escalation are not automatically inferred by MEPO 0.3.

## J. Templates included in the repository

The `data/templates/` directory contains CSV/JSON starter templates for:

- segment-level asset/capital assumptions;
- daily maintenance and third-party capacity;
- homogeneous demand cohorts;
- scenario metadata and data provenance.

The templates are input collection aids, not a fully automated importer. Validate/transform them into the canonical `AssetPortfolioScenario` JSON contract before solving.

## K. Portfolio decision review checklist

For each candidate purchase, review at least:

1. incremental NPV versus no-new-purchase baseline;
2. purchase capex and cash budget remaining;
3. demand fulfilment gain and remaining unmet demand;
4. capacity binding days and maintenance/turnaround sensitivity;
5. acquisition cost, procurement lead and useful-life fit;
6. residual-value downside;
7. logistics and per-rental service/risk cost sensitivity;
8. third-party capacity and commission sensitivity;
9. demand/channel-share downside and lost-demand bias;
10. joint adverse scenario, not merely one-factor sensitivity.

Do not infer independent-owner profit from platform commission. Supplier acquisition, maintenance and opportunity costs are private unless separately collected with consent.
