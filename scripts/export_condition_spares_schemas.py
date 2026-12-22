"""Export condition-assessment and spare-aware maintenance JSON Schemas."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.condition import (
    AssetConditionObservation, AssetConditionPolicy, AssetConditionAssessment,
    AssetConditionAssessmentReport,
)
from mepo.economics.spares import (
    MaintenancePartRequirement, SparePartInventory, SparePartSupplierOption,
    SpareAwareMaintenanceScenario, SparePurchaseOrderDecision,
    SpareInventoryProjection, SpareAwareMaintenancePlan,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "schemas" / "economics"
MODELS = {
    "asset_condition_observation.schema.json": AssetConditionObservation,
    "asset_condition_policy.schema.json": AssetConditionPolicy,
    "asset_condition_assessment.schema.json": AssetConditionAssessment,
    "asset_condition_assessment_report.schema.json": AssetConditionAssessmentReport,
    "maintenance_part_requirement.schema.json": MaintenancePartRequirement,
    "spare_part_inventory.schema.json": SparePartInventory,
    "spare_part_supplier_option.schema.json": SparePartSupplierOption,
    "spare_aware_maintenance_scenario.schema.json": SpareAwareMaintenanceScenario,
    "spare_purchase_order_decision.schema.json": SparePurchaseOrderDecision,
    "spare_inventory_projection.schema.json": SpareInventoryProjection,
    "spare_aware_maintenance_plan.schema.json": SpareAwareMaintenancePlan,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        payload = model.model_json_schema(mode="validation")
        (OUT / filename).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Exported {len(MODELS)} condition/spare schemas to {OUT}")


if __name__ == "__main__":
    main()
