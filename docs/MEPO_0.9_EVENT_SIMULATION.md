# MEPO 0.9.0 — Discrete-Event Operational Simulation

## Purpose and boundary

MEPO 0.9 adds a reproducible discrete-event simulator for policy experiments. It is an analytical model, not a production booking, owner-contact, payment, dispatch or asset-tracking system. The model accepts an already calibrated scenario and simulates event paths; it does not automatically estimate all inputs from MEPO 0.4–0.6.

The simulator asks: given a segment-level arrival process, fixed listing choice probabilities, listing capacities, supplier response behavior, rental duration and asset downtime, how do operating policies compare over repeated stochastic paths?

## Event sequence

1. A request arrives according to a stationary Poisson process for its segment.
2. A reduced-form customer choice draw selects either the no-purchase outside option or one of the specified listings.
3. A customer cancellation may occur before the requested start.
4. For a third-party listing, the owner may respond before the response cutoff, reject, accept, or fail to respond. Conditional on acceptance, a separate fulfilment/no-show event is sampled.
5. At the delivery attempt, the exact selected listing's capacity pool is checked. No cross-channel substitution is allowed.
6. A successful delivery occupies one physical capacity unit for a lognormal rental duration, optionally extended.
7. At return, cleaning and probabilistic maintenance downtime delay the next availability of that same unit.
8. Rentals still active at the simulation horizon are right-censored for occupancy and observed-duration reporting.

## Event ordering and horizon

The event queue uses `(time_hours, priority, sequence)` for deterministic tie-breaking. Returns are processed before same-time customer cancellations, supplier outcomes, delivery attempts and arrivals. Customer cancellations are processed before a delivery attempt at the same timestamp. A request arriving near the end of the horizon may remain unresolved; the report explicitly counts selected requests pending at the horizon and accepted suppliers pending delivery. Those are not recorded as supplier failures.

Requests arrive only during `[0, horizon_days * 24)`. Events after the horizon are not processed. This creates right-censoring near the end of the run and must be considered when choosing a sufficiently long horizon or analysing short periods.

## Randomness and policy comparison

Poisson arrival streams are seeded independently by stable segment IDs. Every request receives deterministic random marks keyed by its stable request ID. `compare_policies` uses the same base seed and stable request-level marks across policies, implementing common random numbers for variance reduction. Policies must have the same horizon and identical segment arrival rates.

This common-random-number comparison is meaningful only when input segments, arrival processes and request identities remain aligned. It does not remove model misspecification or uncertainty in calibrated parameters.

## Customer choice and fixed Listing rule

`no_purchase_probability + sum(listing_choice probabilities) = 1` for every segment. Choice weights describe only alternatives that were actually exposed. Once a request selects a listing, its channel and listing ID are fixed. If that listing is unavailable, the request fails at that listing; it is not routed to another asset or ownership channel.

The choice probabilities are reduced-form inputs informed by MEPO 0.5. MEPO 0.9 does not re-estimate the MNL model inside the event loop.

## Supplier response process

For third-party listings, the model separates:

- probability of responding before the cutoff;
- response latency conditional on response;
- acceptance conditional on response;
- fulfilment conditional on acceptance;
- delivery delay conditional on an accepted offer.

A customer cancellation before a supplier response withdraws the offer and is excluded from the resolved-offer response-rate denominator. Offers still pending at the horizon are also excluded. A supplier acceptance that has not yet reached its delivery attempt at the horizon is separately counted as pending, not a no-show.

## Asset capacity and rental duration

Each listing has a separate pool of zero or more identical units. A unit is reusable only after rental return plus cleaning and simulated maintenance downtime. `capacity_units=0` is allowed to represent a listing that remains visible but cannot fulfil a request.

Rental duration is sampled from a lognormal distribution parameterized by arithmetic mean and coefficient of variation (CV). If CV is zero, duration is deterministic. A Bernoulli extension event may add an integer number of days. This is a modelling choice: the Kaplan-Meier estimator in 0.4 does not itself justify a lognormal tail or supply a CV. Fit and validate the duration distribution against event-level data before observed-data policy use.

## Contribution accounting

Per fulfilled rental, the simulator mirrors the management-contribution formula used in `mepo.economics.portfolio._unit_contribution`:

- owned listing: rental amount + collected delivery fee;
- third-party listing: commission on the owner's asking rent + collected delivery fee;
- both channels: less payment fee on rent plus delivery fee, logistics cost, platform service cost and expected risk cost.

The contribution is discounted from delivery time using the configured annual discount rate. The simulator recognizes the management contribution at delivery time and does not model actual cash settlement. It does not include purchase capex, owned fixed-cost carry, taxes, financing, refunds, refundable deposits, working capital, settlement timing or IFRS revenue classification. It is therefore an operating contribution metric, not NPV or a complete profit statement. Use MEPO 0.7/0.8 for strategic acquisition economics.

## CSV assembly and execution

The analyst-facing configuration templates are under `data/templates/simulation/`. `examples.simulation.assemble_simulation_config` checks exact CSV headers, parses numeric fields, joins segment choices to Listing IDs, validates owner policies and emits the canonical Pydantic-validated JSON input. Use `examples.simulation.run_simulation` to execute one policy or `examples.simulation.run_synthetic_digital_twin` to reproduce the included three-policy comparison.

## Outputs

- replication-level KPIs;
- mean, standard deviation, P05, median and P95 across replications;
- response, acceptance, no-response, fulfilment and capacity-failure counts;
- pending-at-horizon and active-rental censoring counts;
- per-listing occupancy, utilization, downtime and contribution;
- input SHA-256 and replication seeds;
- optional event trace for exactly one replication.

P05/P95 are empirical simulation quantiles, not confidence intervals and not prediction intervals for the real market. `fulfilment_rate_selected_requests` is the share of selected requests delivered within the simulation horizon; requests still pending or accepted-but-awaiting-delivery at the horizon remain in its denominator and are counted separately, so this is not an eventual conversion probability.

## Calibration map

| Simulator parameter | Candidate evidence | Caution |
|---|---|---|
| arrivals/day | 0.4 demand request rates | adjust rate units and seasonality; 0.9 currently assumes stationary Poisson arrivals |
| listing choice probability | 0.5 choice estimates | use only exposed listings and retain no-purchase option |
| response/acceptance/fulfilment | 0.6 owner events | estimate each conditional probability separately; account for unresolved offers |
| duration mean | 0.4 Kaplan-Meier/RMST and return observations | RMST is restricted to tau; not necessarily an unrestricted mean |
| duration CV/distribution | event-level rental durations | estimate/validate distribution; never infer CV from KM mean alone |
| extension probability/days | 0.4 extension records | conditional on current rental age/segment may be needed later |
| downtime/maintenance | P1 asset service events | distinguish cleaning, maintenance, repair and write-off |
| cost/revenue per rental | reconciled financial and cost events | ensure 1P/3P accounting treatment is consistent with policy |

## Known limitations and next work

- Stationary homogeneous Poisson arrivals; no time-varying demand profile or correlated arrival bursts.
- One selected listing per request; no full choice-set MNL draw inside the engine.
- Separate listing-level resource pools; no cross-listing physical-asset deduplication.
- No owner shared-capacity constraint across distinct listings.
- No road-network, vehicle capacity, route sequence, traffic or dispatch optimization; delivery delay is exogenous.
- No owned fleet procurement, capex, depreciation, fixed asset cost or cash-flow simulation in 0.9.
- No refunds, deposits, payment failure, loss/write-off competing risks or customer support queue.
- No warm-up period, batch means or autocorrelation-aware confidence intervals; replications are independent runs.
- Supplier and duration parameters are fixed within a replication; no learning/adaptation.

Next research steps: non-stationary and correlated demand, shared physical asset identities across listings, capacity constraints across owners, calibrated duration survival sampling with competing risks, routing-derived delivery delays, and linkage to 0.7/0.8 strategic sourcing policies.
