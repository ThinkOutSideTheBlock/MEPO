# MEPO 0.3.1 — Independent Model Audit & Business Decision Readiness

**Purpose:** determine what the current asset-portfolio model can credibly support in the medical-equipment rental business, what it cannot yet support, and the evidence required before a real investment decision.

## 1. Verdict

MEPO 0.3.1 is a reproducible research kernel containing a useful deterministic purchase-and-capacity planning model. It is not a marketplace product and does not implement a booking, payment, supplier or dispatch workflow.

The mathematical core is suitable for **conditional scenario analysis**: given fixed channel-specific demand, owner prices, third-party capacity, costs and asset-life inputs, it selects a time-zero owned-asset purchase portfolio and aggregate fulfilled rental quantities that maximize the stated deterministic cash-flow NPV.

It is not yet a causal model of the marketplace and should not be used as an automatic purchasing instruction. Its current synthetic example produces only a small incremental NPV relative to the modeled capex, and that result is sensitive to demand and acquisition cost.

## 2. Business rules represented correctly

1. Independent owners set their own asking prices. These are input parameters, not MEPO decision variables.
2. The platform earns the configured percentage commission on independent-owner equipment rental value.
3. The platform sets the prices of its own assets; the current portfolio model receives the resulting whole-rental quote as an input. It does not yet optimize that quote.
4. Customers select listings. Demand cohorts are already split into owned-listing and third-party-listing channels. The model does not reassign demand between channels.
5. The platform controls logistics analytically. A per-rental full delivery-and-collection cost is an input to the portfolio model; detailed routing is a separate model.

## 3. Mathematical audit

The decision variables are integer new purchases by category/location segment and integer accepted quantities by demand cohort. The objective is:

- discounted per-rental platform contribution for owned listings and independent-owner listings;
- less future carrying costs for existing and new owned fleet;
- less time-zero acquisition capex;
- plus horizon-end residual value of new purchases.

The model enforces daily owned capacity, daily exogenous third-party capacity, procurement lead time, integer demand bounds, service floors and a shared capital budget. The cash-flow event ledger is reconstructed independently from the solution and reconciled to the objective.

The 0.3.1 sensitivity correction prevents a base-case sensitivity run from accidentally replacing every segment's commission rate with the first segment's rate. An explicit commission-rate sensitivity value remains a deliberately uniform global shock. The output echoes the rate used for every segment.

A hand-calculated two-segment case verifies the global capital-budget decision: with a budget that permits only one purchase, the model selects the segment with the higher incremental NPV. A separate test ensures that owned purchases do not increase third-party capacity or take over demand already assigned to third-party listings.

## 4. Reproduced synthetic result — not a real recommendation

The 90-day example returns:

- optimized modeled NPV: 7,924,618.71 Toman;
- no-new-purchase baseline: 7,532,295.98 Toman;
- incremental NPV from one bilirubin-device purchase: 392,322.73 Toman;
- acquisition cash outflow: 18,000,000 Toman;
- selected hospital-bed purchases: zero.

The incremental NPV is approximately 2.18% of acquisition capex. Under the same synthetic assumptions and holding residual value fixed, the purchase-cost break-even point is approximately 18.39 million Toman. A 50% demand reduction or 20% higher acquisition cost removes the purchase decision. A 45% annual discount rate leaves only about 36,155 Toman incremental NPV.

This does not show that bilirubin devices are profitable in the real market. It shows that the model behaves consistently on the provided synthetic fixture and that the toy decision is economically fragile.

## 5. Critical interpretation boundary: this is not yet full buy-vs-marketplace substitution

Because the current business model is listing-based, customers have already selected (or are forecast to select) owned or independent listings before the optimization model runs. The model therefore cannot answer:

> If the platform buys one more device, how many customers will newly choose the platform-owned listing rather than an independent owner's listing?

Nor can it answer:

> If the platform changes the commission or offers supplier incentives, how many owners will add capacity, change availability or leave the marketplace?

Those are demand-estimation, customer-choice and supplier-response questions. The 0.3 purchase recommendation is conditional on the supplied owned-listing demand and third-party capacity. It must not be interpreted as a complete market-level sourcing equilibrium.

## 6. Financial boundary

The NPV basis is pre-tax, unlevered, nominal management cash flow before working capital. The current model:

- applies the payment processor fee to rental amount plus customer delivery fee;
- uses percentage commission on third-party rental value only;
- shows third-party gross rental cash and supplier remittance separately in the event ledger;
- includes cash delivery fees and the full logistics cost once;
- excludes refundable deposits from rental contribution;
- includes purchase capex and new-asset terminal residual value;
- treats current owned-asset acquisition cost as sunk and includes its future carrying costs, but excludes its terminal resale value;
- does not model tax, debt/interest, working capital, inflation/escalation, refunds, chargebacks or dated intra-rental settlement flows.

The output is a management cash-flow analysis, not statutory revenue recognition or a complete enterprise valuation. A real decision must use a consistent nominal/real discount basis and source-reconciled treatment of taxes, payment fees, discounts, refunds and supplier settlement.

## 7. What is required to make the model useful for actual profit decisions

Use at least one city and one or two equipment categories as the first empirical slice. Build daily or event-level source data for:

- every request, including unfulfilled/lost demand during stockouts;
- the listing/channel selected, quoted price, delivery promise and conversion outcome;
- actual rental duration, extensions, return time and ready-for-next-rental time;
- owner-posted rental prices, actual commission terms and net supplier capacity after existing commitments;
- owned-asset purchase/setup quotes, useful life, resale value and lead time;
- storage, insurance, maintenance, cleaning, repairs, damage, service and downtime;
- complete delivery and collection costs by segment/zone/route;
- payment processor rate/base, discounts, refunds, tax treatment and supplier payment timing.

Cohort demand must be estimated without conditioning only on completed rentals; otherwise periods when inventory was unavailable will look like low demand. Keep `observed`, `estimated` and `synthetic` provenance separate.

For an actual investment review, compare at least:

1. no-new-purchase baseline;
2. base demand and cost case;
3. low-demand / high-cost downside;
4. adverse joint scenario combining demand, return delays, supplier capacity, acquisition cost and logistics;
5. residual-value downside and useful-life sensitivity.

Do not treat one-factor sensitivity as a probability distribution.

## 8. Next model sequence

The next release should not be a booking product. The research sequence should be:

### 0.4 — Empirical demand and duration estimation

Estimate demand by category/region/channel, rental-duration and return distributions, stockout-censored demand, conversion as a function of displayed price/ETA/quality, and owner available-capacity reliability. Validate out of sample.

### 0.5 — Integrated sourcing and inventory planning

Extend deterministic planning to supplier capacity commitments, inventory transfers and multi-period purchase timing only after demand and supply estimates are calibrated. Preserve the customer-selected listing rule unless a separately estimated choice model explicitly represents the probability of choosing each listing.

### 0.6 — Digital twin and simulation optimization

Simulate customer arrivals, rental durations, late returns, maintenance, owner availability and logistics. Validate the simulator against observed operational distributions before optimizing policies against it.

### 0.7 — Marketplace economics and game theory

Model supplier participation, owner price/capacity response, commission and incentive policies only when behavioural data are available. Do not invent supplier utility parameters and call the result an equilibrium prediction.

### 0.8 — Stochastic and robust optimization

Introduce scenario-based, chance-constrained or distributionally robust decisions using empirically defensible uncertainty sets.

## 9. Release decision

**MEPO 0.3.1 is accepted as a deterministic research model for scenario analysis and controlled shadow analysis.** It is not production-ready and not an investment authority until source data, customer-choice response, supplier capacity, lifecycle costs and cash timing are calibrated and downside scenarios reviewed.
