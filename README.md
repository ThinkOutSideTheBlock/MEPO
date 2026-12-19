# MEPO — Medical Equipment Marketplace Optimization Framework

**Project type:** modular analytical research kernel / decision laboratory.  
**Current baseline:** 0.3.1.  
**Not:** a marketplace product, booking backend, payment system, supplier portal, or live dispatch application.

## In one sentence

MEPO helps a medical-equipment rental business decide **what equipment to own, how much independent-owner capacity to source, where and when to deploy capacity, and which financial/operating policies create the strongest sustainable economic value**—using reproducible economic, financial, game-theoretic, simulation, and operations-research models.

## The business model represented

- Independent equipment owners set their own rental asking prices; the platform earns a percentage commission.
- The platform owns some equipment and sets rental prices for those assets.
- Customers select specific listings. Models must not silently move demand between owned and independent listings unless customer choice is explicitly modelled.
- The platform controls logistics analytically; vehicles may be owned or contracted.

## What the current model solves

Version 0.3.1 contains a deterministic, multi-segment asset portfolio model. Given demand cohorts already split between owned and third-party listings, third-party capacity, prices, costs, lead times, turnaround, capital budget, and lifecycle assumptions, it chooses how many owned assets to purchase at time zero and how much demand to fulfil in each cohort to maximize pre-tax, unlevered, nominal management cash-flow NPV before working capital.

This is conditional on supplied inputs. It does **not** yet estimate demand, customer choice, owner participation, or how buying more owned equipment changes the channel mix.

## What the completed framework is intended to solve

A calibrated decision framework for:

1. demand, rental-duration, returns, and lost-demand estimation;
2. customer choice between owned and independent listings;
3. supplier participation, capacity reliability, and response to commissions/incentives;
4. owned-asset pricing and lifecycle economics;
5. owned-versus-third-party capacity portfolio and procurement timing;
6. multi-period inventory, replenishment, maintenance, and turnaround;
7. delivery/collection routing and logistics capacity planning;
8. cash flow, NPV, working capital, downside risk, and sensitivity;
9. stochastic/robust optimization and digital-twin policy experiments;
10. game-theoretic marketplace policy and incentive design.

The long-run objective is to maximize the platform's risk-adjusted economic value while respecting capital, capacity, service, quality, and safety constraints. Platform profit, supplier economics, customer outcomes, and marketplace welfare are reported separately.

## Repository guide

- `mepo/` — reusable analytical models.
- `schemas/` — input and result contracts.
- `examples/` — reproducible toy scenarios.
- `tests/` — unit, adversarial, property, and oracle tests.
- `data/synthetic/` — synthetic test data; not market evidence.
- `data/templates/` — templates for approved real-data preparation.
- `experiments/` — real-data and synthetic experiment workspaces.
- `docs/governance/` — mission, workflow, and repository conventions.
- `docs/` — model specifications and technical documentation.
- `reports/` — audit and decision reports.
- `outputs/` — reproducible example outputs.

Read first: `docs/governance/PROJECT_MISSION.md`, `docs/governance/RESEARCH_WORKFLOW.md`, and `docs/MEPO_GOVERNANCE.md`.

## Reproduce the current baseline

```bash
python -m pip install -c constraints.txt -e '.[test]'
python -m examples.portfolio.build_toy_scenario
python -m examples.portfolio.run_toy_portfolio
python -m examples.portfolio.run_toy_sensitivity
python -m examples.inventory.run_toy_inventory
python -m pytest -q
pytest -q
```

## Evidence and decision-readiness warning

All published toy portfolio numbers are synthetic. Solver optimality only certifies the implemented deterministic model under its supplied data and stated formulation. It does not certify forecast quality, customer response, supplier response, accounting policy, medical suitability, or actual profitability. Before recommending real asset purchases, use reconciled real data and the collection guide in `docs/MEPO_0.3_REAL_DATA_COLLECTION_GUIDE.md`.
