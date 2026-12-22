"""Export MEPO 0.19 asset-reliability and maintenance-decision JSON Schemas."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.reliability import (
    AssetReliabilityEstimate, ReliabilityGroupEstimate,
    AssetReliabilityRunReport, AssetReliabilityOutput,
)
from mepo.economics.preventive import (
    MaintenanceTeamCapacity, PreventiveMaintenanceTask, PreventiveMaintenanceScenario,
    PreventiveMaintenanceCandidateEvaluation, PreventiveMaintenanceTaskDecision, PreventiveMaintenancePlan,
)
from mepo.economics.maintenance import (
    MaintenanceAlternative, MaintenanceDecisionScenario, MaintenanceOptionEvaluation,
    AssetMaintenanceDecision, MaintenanceDecisionReport,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "schemas" / "economics"
MODELS = {
    "asset_reliability_estimate.schema.json": AssetReliabilityEstimate,
    "asset_reliability_group_estimate.schema.json": ReliabilityGroupEstimate,
    "asset_reliability_run_report.schema.json": AssetReliabilityRunReport,
    "asset_reliability_output.schema.json": AssetReliabilityOutput,
    "maintenance_alternative.schema.json": MaintenanceAlternative,
    "maintenance_decision_scenario.schema.json": MaintenanceDecisionScenario,
    "maintenance_option_evaluation.schema.json": MaintenanceOptionEvaluation,
    "asset_maintenance_decision.schema.json": AssetMaintenanceDecision,
    "maintenance_decision_report.schema.json": MaintenanceDecisionReport,
    "maintenance_team_capacity.schema.json": MaintenanceTeamCapacity,
    "preventive_maintenance_task.schema.json": PreventiveMaintenanceTask,
    "preventive_maintenance_scenario.schema.json": PreventiveMaintenanceScenario,
    "preventive_maintenance_candidate_evaluation.schema.json": PreventiveMaintenanceCandidateEvaluation,
    "preventive_maintenance_task_decision.schema.json": PreventiveMaintenanceTaskDecision,
    "preventive_maintenance_plan.schema.json": PreventiveMaintenancePlan,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        payload = model.model_json_schema(mode="validation")
        (OUT / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Exported {len(MODELS)} reliability/maintenance schemas to {OUT}")


if __name__ == "__main__":
    main()
