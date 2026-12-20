# MEPO — Project Mission and Decision Problem

## What MEPO is

MEPO (Medical Equipment Marketplace Optimization Framework) is a modular analytical research kernel and decision laboratory. It is not a marketplace application, booking backend, payment service, supplier portal, or live dispatch system.

It consumes structured business data and explicit assumptions, estimates uncertain business quantities, formulates decision models, solves optimization problems, simulates policy outcomes, and produces reproducible decision reports.

## Business setting

The business is a listing-based medical-equipment rental marketplace with two supply channels:

1. **Independent owners (third-party / 3P):** each owner sets the asking rental price for their equipment. The platform earns a percentage commission. MEPO must not modify an owner's asking price.
2. **Platform-owned equipment (first-party / 1P):** the platform owns the asset and sets its own rental rate card.

Customers select a particular listing. Unless a model explicitly studies customer choice, demand must remain assigned to the channel/listing selected in the input data. The platform controls logistics analytically; the fleet may be owned or contracted.

## The core decision problem

Given limited capital, demand across equipment categories and geographic areas, independent-owner capacity, asset prices and lifecycle costs, logistics costs, and service requirements:

- how many assets should the platform own;
- how much capacity should it source from independent owners;
- where and when should capacity be available;
- how should owned-asset rates and platform commission policies be evaluated;
- how should inventory, procurement, maintenance, and logistics capacity be planned;
- which policy produces the strongest sustainable economic outcome under uncertainty?

The long-run ambition is to maximize the platform's risk-adjusted economic value while respecting capital, capacity, service, quality, and safety constraints. Platform profit, supplier economics, customer outcomes, and total marketplace welfare must be reported separately; they must not be collapsed into one metric without an explicit normative choice.

## What is being solved now (MEPO 0.6.0)

The 0.3.1 portfolio model is a deterministic, multi-segment asset portfolio planning problem. It chooses the number of new platform-owned assets to purchase at time zero and the aggregate fulfilment quantities for demand cohorts whose channel (owned or third-party) is already specified. It maximizes pre-tax, unlevered, nominal management cash-flow NPV before working capital over a fixed horizon, conditional on supplied demand, prices, costs, and third-party capacity. The 0.4.0 estimation layer adds descriptive demand and rental-duration estimators. The 0.5.0 layer adds an observational multinomial-logit model of actual listing exposures with an explicit no-purchase alternative. The 0.6.0 layer adds descriptive response/acceptance estimates for actual owner offers and fulfillment reliability conditional on owner acceptance.

The choice estimator is not causal. The 0.6 supplier estimator is also descriptive: it does not identify how owner behaviour changes when commission, incentives, or platform selection policy changes, and its confidence intervals are not owner-cluster robust.

## What MEPO should solve when complete

A calibrated decision framework that can jointly inform:

- demand and rental-duration estimation, including censored/lost demand;
- customer choice between owned and independent listings;
- independent supplier participation, capacity, and response to commission/incentive policies;
- owned-asset pricing and lifecycle economics;
- owned-versus-third-party capacity portfolio and procurement timing;
- multi-period inventory, replenishment, maintenance, and turnaround;
- delivery/collection routing and capacity planning;
- cash flow, NPV, working capital, downside risk, and sensitivity;
- stochastic/robust optimization and simulation of alternative policies;
- game-theoretic and mechanism-design analysis once behaviour is empirically identified.

## Explicit non-goals

No customer or supplier app, listing website, reservation or payment execution, authentication, database locking, customer support, live dispatch, medical diagnosis, clinical triage, or device certification is implemented in this repository. Small workflow examples may be analytical fixtures only.

## Evidence rule

Synthetic outputs validate code mechanics only. They are not empirical evidence of demand, customer behaviour, profitability, optimal commission, or investment attractiveness. Real recommendations require source-reconciled business data, documented assumptions, sensitivity and out-of-sample validation.
