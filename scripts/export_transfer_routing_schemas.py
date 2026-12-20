"""Export JSON Schemas for MEPO 0.13 asset-level transfer vehicle routing."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.operations.transfer_routing import (
    AssetTransferRoutingPlan, AssetTransferRoutingScenario,
    TransferRoutingAsset, TransferRoutingLane, TransferRoutingZone, TransferTravelArc,
)
from mepo.schemas import RouteTaskInput
from mepo.simulation.contracts import ScheduledAssetTransfer


def main() -> None:
    outputs = {
        Path("schemas/vehicle_routing"): {
            "asset_transfer_routing_scenario": AssetTransferRoutingScenario,
            "asset_transfer_routing_plan": AssetTransferRoutingPlan,
            "transfer_routing_asset": TransferRoutingAsset,
            "transfer_routing_zone": TransferRoutingZone,
            "transfer_routing_lane": TransferRoutingLane,
            "transfer_travel_arc": TransferTravelArc,
            "route_task_input": RouteTaskInput,
        },
        Path("schemas/simulation"): {
            "scheduled_asset_transfer": ScheduledAssetTransfer,
        },
    }
    count = 0
    for destination, models in outputs.items():
        destination.mkdir(parents=True, exist_ok=True)
        for name, model in models.items():
            path = destination / f"{name}.schema.json"
            path.write_text(
                json.dumps(model.model_json_schema(mode="validation"), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            count += 1
    print(f"Exported {count} JSON Schemas for MEPO 0.13 vehicle routing")


if __name__ == "__main__":
    main()
