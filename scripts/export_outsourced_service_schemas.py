"""Export canonical JSON Schemas for the 0.26 outsourced-service contracts."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mepo.estimation.outsourced_service import (
    AalenJohansenStep,
    OutsourcedServiceCalibrationReport,
    OutsourcedServiceCostDataQuality,
    OutsourcedServiceCostDistribution,
    OutsourcedServiceReworkSummary,
    OutsourcedServiceSLASummary,
    OutsourcedServiceStageEstimate,
)
from mepo.estimation.outsourced_service_contracts import (
    OutsourcedServiceCaseRecord,
    OutsourcedServiceCostLinkRecord,
    OutsourcedServiceObservationDataset,
)

OUT = ROOT / "schemas" / "estimation"
MODELS = {
    "outsourced_service_case.schema.json": OutsourcedServiceCaseRecord,
    "outsourced_service_cost_link.schema.json": OutsourcedServiceCostLinkRecord,
    "outsourced_service_input.schema.json": OutsourcedServiceObservationDataset,
    "aalen_johansen_step.schema.json": AalenJohansenStep,
    "outsourced_service_stage_estimate.schema.json": OutsourcedServiceStageEstimate,
    "outsourced_service_sla_summary.schema.json": OutsourcedServiceSLASummary,
    "outsourced_service_cost_data_quality.schema.json": OutsourcedServiceCostDataQuality,
    "outsourced_service_cost_distribution.schema.json": OutsourcedServiceCostDistribution,
    "outsourced_service_rework_summary.schema.json": OutsourcedServiceReworkSummary,
    "outsourced_service_result.schema.json": OutsourcedServiceCalibrationReport,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        payload = model.model_json_schema(mode="validation")
        (OUT / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Exported {len(MODELS)} outsourced-service schemas to {OUT}")


if __name__ == "__main__":
    main()
