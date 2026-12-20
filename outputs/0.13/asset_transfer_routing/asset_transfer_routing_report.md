# MEPO 0.13 — Asset-Level Transfer and Vehicle Routing

- Scenario: `synthetic_asset_level_vehicle_routing_2d`
- Status: `optimal`
- Category: `oxygen_concentrator`
- Planning date: `2026-01-05`
- Aggregate planned moves: 2
- Physical assets routed: 2
- Unassigned/unrouted assets: 0
- Aggregate lane transfer cost (Toman): 360,000
- Vehicle route cost (Toman): 665,000

## Route batches

| Period | Status | Routes | Assets routed | Unassigned decisions |
|---:|---|---:|---:|---:|
| 1 | optimal | 1 | 2 | 0 |

## Simulation hand-off

`simulation_schedule.json` contains exactly the `ScheduledAssetTransfer` fields. Copy its array into `EventSimulationConfig.scheduled_asset_transfers`; the routed service-complete arrival time is retained and validated against the lane minimum travel time.

## Cost interpretation

Aggregate lane transfer cost and vehicle route cost are reported separately. They are not summed because lane cost may already include some contracted transport economics.

## Limitations

- homogeneous vehicles only; one daily batch supports at most nine physical asset moves (18 tasks)
- no time-dependent traffic, driver breaks, reloads, multi-trip vehicle scheduling or stochastic travel
- aggregate rebalancing and vehicle routing are sequential, not a single integrated MILP
- vehicle route cost and aggregate lane transfer cost are reported separately because they may overlap
- a routed plan is analytical and not a production dispatch instruction
