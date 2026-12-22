"""Export condition-assessment and spare-aware maintenance JSON Schemas."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.condition import (
    AssetConditionObservation, AssetConditionPolicy, AssetConditionAssessment,
    AssetConditionAssessmentReport,
)
from mepo.economics.stochastic_spares import (
    CorrectiveSpareDemand, SupplierDeliveryShock, SpareUncertaintyScenario,
    EmergencySpareSupplierOption, StochasticSparePlanningScenario,
    StochasticFirstStageOrder, StochasticEmergencyOrder, StochasticInventoryDay,
    StochasticUnmetSpareDemand, StochasticSpareScenarioResult, StochasticSparePlanningResult,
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
    "corrective_spare_demand.schema.json": CorrectiveSpareDemand,
    "supplier_delivery_shock.schema.json": SupplierDeliveryShock,
    "spare_uncertainty_scenario.schema.json": SpareUncertaintyScenario,
    "emergency_spare_supplier_option.schema.json": EmergencySpareSupplierOption,
    "stochastic_spare_planning_scenario.schema.json": StochasticSparePlanningScenario,
    "stochastic_first_stage_order.schema.json": StochasticFirstStageOrder,
    "stochastic_emergency_order.schema.json": StochasticEmergencyOrder,
    "stochastic_inventory_day.schema.json": StochasticInventoryDay,
    "stochastic_unmet_spare_demand.schema.json": StochasticUnmetSpareDemand,
    "stochastic_spare_scenario_result.schema.json": StochasticSpareScenarioResult,
    "stochastic_spare_planning_result.schema.json": StochasticSparePlanningResult,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        payload = model.model_json_schema(mode="validation")
        (OUT / filename).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Exported {len(MODELS)} condition/spare schemas to {OUT}")


if __name__ == "__main__":
    main()
