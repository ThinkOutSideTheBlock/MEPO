"""Export MEPO 0.16 multi-category integrated-operations JSON Schemas."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.lifecycle import AssetLifecycleProfile, AssetLifecycleValuation, LifecycleValuationReport
from mepo.operations.integrated import (
    IntegratedAsset, IntegratedAssetBalance, IntegratedAssetMove,
    IntegratedDemand, IntegratedDemandOutcome, IntegratedLane,
    IntegratedOperationsPlan, IntegratedOperationsScenario,
    IntegratedPurchaseDecision, IntegratedRouteSelection, IntegratedTripSelection,
    IntegratedTravelArc, IntegratedZone,
)


def main() -> None:
    out = Path("schemas/integrated_operations")
    out.mkdir(parents=True, exist_ok=True)
    models = {
        "integrated_operations_scenario.schema.json": IntegratedOperationsScenario,
        "integrated_operations_plan.schema.json": IntegratedOperationsPlan,
        "integrated_asset.schema.json": IntegratedAsset,
        "integrated_lane.schema.json": IntegratedLane,
        "integrated_demand.schema.json": IntegratedDemand,
        "integrated_zone.schema.json": IntegratedZone,
        "integrated_travel_arc.schema.json": IntegratedTravelArc,
        "integrated_demand_outcome.schema.json": IntegratedDemandOutcome,
        "integrated_asset_balance.schema.json": IntegratedAssetBalance,
        "integrated_route_selection.schema.json": IntegratedRouteSelection,
        "integrated_trip_selection.schema.json": IntegratedTripSelection,
        "integrated_purchase_decision.schema.json": IntegratedPurchaseDecision,
        "integrated_asset_move.schema.json": IntegratedAssetMove,
        "asset_lifecycle_profile.schema.json": AssetLifecycleProfile,
        "asset_lifecycle_valuation.schema.json": AssetLifecycleValuation,
        "lifecycle_valuation_report.schema.json": LifecycleValuationReport,
    }
    for filename, model in models.items():
        path = out / filename
        path.write_text(json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    economics_out = Path("schemas/economics")
    economics_out.mkdir(parents=True, exist_ok=True)
    for filename, model in {
        "asset_lifecycle_profile.schema.json": AssetLifecycleProfile,
        "asset_lifecycle_valuation.schema.json": AssetLifecycleValuation,
        "asset_lifecycle_valuation_report.schema.json": LifecycleValuationReport,
    }.items():
        (economics_out / filename).write_text(
            json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Exported {len(models)} integrated/economics schemas to {out} and {economics_out}")


if __name__ == "__main__":
    main()
