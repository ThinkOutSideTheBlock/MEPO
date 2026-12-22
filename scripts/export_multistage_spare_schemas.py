"""Export JSON Schemas for MEPO 0.24 multistage spare planning."""
from __future__ import annotations
import json
from pathlib import Path
from mepo.economics.multistage_spares import (
    ExistingSparePurchaseOrder, TreeSupplierDeliveryShock, SpareScenarioTreeNode, MultistageSparePlanningScenario,
    MultistageOrderDecision, MultistageInventoryNodeProjection, MultistageNodeCost,
    MultistageLeafCost, MultistageSparePlanningResult,
)

MODELS = {
    "existing_spare_purchase_order.schema.json": ExistingSparePurchaseOrder,
    "tree_supplier_delivery_shock.schema.json": TreeSupplierDeliveryShock,
    "spare_scenario_tree_node.schema.json": SpareScenarioTreeNode,
    "multistage_spare_planning_scenario.schema.json": MultistageSparePlanningScenario,
    "multistage_order_decision.schema.json": MultistageOrderDecision,
    "multistage_inventory_node_projection.schema.json": MultistageInventoryNodeProjection,
    "multistage_node_cost.schema.json": MultistageNodeCost,
    "multistage_leaf_cost.schema.json": MultistageLeafCost,
    "multistage_spare_planning_result.schema.json": MultistageSparePlanningResult,
}

def main() -> None:
    out = Path("schemas/economics")
    out.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        (out / filename).write_text(json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Exported {len(MODELS)} multistage spare schemas to {out}")

if __name__ == "__main__":
    main()
