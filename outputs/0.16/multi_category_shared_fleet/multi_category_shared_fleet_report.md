# MEPO 0.16 — Synthetic Multi-Category Shared-Fleet Demonstration

> All inputs and results in this report are synthetic software fixtures, not observed marketplace evidence or operating recommendations.

- Scenario: `synthetic_two_category_shared_fleet_0_16`
- Solver status: **optimal**
- Categories in one solve: oxygen_concentrator, wheelchair
- Unique physical assets: 2
- Fleet vehicles: 1
- Selected physical transfers: 2
- Demand served: 2
- Demand unmet: 0
- Objective cost: 496,666.67 Toman

## Shared vehicle route columns

### Period 1 — `MIXED-VAN-01`
- Assets: OXY-001, WCH-001
- Categories: oxygen_concentrator, wheelchair
- Maximum load: 2.00 units; 13.00 kg; 0.800 m³
- Declared capacity: 2.00 units; 20.00 kg; 1.000 m³

## Positive-demand outcomes

| Category | Zone | Period | Demand | Served | Unmet |
|---|---|---:|---:|---:|---:|
| oxygen_concentrator | ZONE-B | 2 | 1 | 1 | 0 |
| wheelchair | ZONE-B | 2 | 1 | 1 | 0 |

## Interpretation boundary

The objective is a model cost under synthetic assumptions. It is not accounting profit, project NPV, or a purchase recommendation. Optimality is scoped to the fully generated, bounded route-column universe and the deterministic assumptions recorded in the plan metadata.
