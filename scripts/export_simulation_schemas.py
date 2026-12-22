"""Export JSON Schemas for the MEPO 0.20 simulation contracts."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.simulation.calibration import (
    CalibrationSourceArtifact, DurationCalibrationProfile, SimulationCalibrationBundle,
)
from mepo.simulation.contracts import (
    EventSimulationConfig,
    AssetReliabilityPolicy,
    ReliabilityPolicyEconomicsInput,
    MetricSummary,
    PolicyComparisonReport,
    SimulationListing,
    DurationSurvivalPoint,
    AssetInitialLocation,
    ScheduledAssetTransfer,
    ScheduledPreventiveMaintenance,
    TransferLane,
    SimulationRunReport,
    SimulationSegment,
    SupplierReliabilityPolicy,
)


def main() -> None:
    destination = Path("schemas/simulation")
    destination.mkdir(parents=True, exist_ok=True)
    models = {
        "event_simulation_config": EventSimulationConfig,
        "asset_reliability_policy": AssetReliabilityPolicy,
        "reliability_policy_economics_input": ReliabilityPolicyEconomicsInput,
        "simulation_segment": SimulationSegment,
        "simulation_listing": SimulationListing,
        "duration_survival_point": DurationSurvivalPoint,
        "duration_calibration_profile": DurationCalibrationProfile,
        "simulation_calibration_bundle": SimulationCalibrationBundle,
        "calibration_source_artifact": CalibrationSourceArtifact,
        "supplier_reliability_policy": SupplierReliabilityPolicy,
        "transfer_lane": TransferLane,
        "asset_initial_location": AssetInitialLocation,
        "scheduled_asset_transfer": ScheduledAssetTransfer,
        "scheduled_preventive_maintenance": ScheduledPreventiveMaintenance,
        "simulation_run_report": SimulationRunReport,
        "policy_comparison_report": PolicyComparisonReport,
        "metric_summary": MetricSummary,
    }
    for name, model in models.items():
        path = destination / f"{name}.schema.json"
        path.write_text(
            json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
