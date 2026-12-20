"""Export JSON Schemas for MEPO's geographic rebalancing model."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.operations.rebalancing import (
    GeographicRebalancingPlan,
    GeographicRebalancingScenario,
    RebalancingDemandOutcome,
    RebalancingInventoryBalance,
    RebalancingLane,
    RebalancingTransferDecision,
    ZonePeriodDemand,
)


def main() -> None:
    destination = Path("schemas/rebalancing")
    destination.mkdir(parents=True, exist_ok=True)
    models = {
        "geographic_rebalancing_scenario": GeographicRebalancingScenario,
        "geographic_rebalancing_plan": GeographicRebalancingPlan,
        "rebalancing_lane": RebalancingLane,
        "zone_period_demand": ZonePeriodDemand,
        "rebalancing_transfer_decision": RebalancingTransferDecision,
        "rebalancing_demand_outcome": RebalancingDemandOutcome,
        "rebalancing_inventory_balance": RebalancingInventoryBalance,
    }
    for name, model in models.items():
        path = destination / f"{name}.schema.json"
        path.write_text(json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
