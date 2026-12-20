"""Export JSON Schemas for the MEPO 0.7 integrated sourcing model."""
from __future__ import annotations

import json
from pathlib import Path

from mepo.economics.stochastic_sourcing import (
    IntegratedSourcingPlan,
    IntegratedSourcingScenario,
    SourcingCohortAllocation,
    SourcingDayBalance,
    SourcingSegment,
    SourcingStateOutcome,
    SourcingUncertaintyState,
    ThirdPartyCapacityScenario,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "schemas" / "sourcing"
MODELS = {
    "integrated_sourcing_scenario.schema.json": IntegratedSourcingScenario,
    "integrated_sourcing_plan.schema.json": IntegratedSourcingPlan,
    "sourcing_segment.schema.json": SourcingSegment,
    "sourcing_uncertainty_state.schema.json": SourcingUncertaintyState,
    "third_party_capacity_scenario.schema.json": ThirdPartyCapacityScenario,
    "sourcing_cohort_allocation.schema.json": SourcingCohortAllocation,
    "sourcing_state_outcome.schema.json": SourcingStateOutcome,
    "sourcing_day_balance.schema.json": SourcingDayBalance,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, model in MODELS.items():
        payload = model.model_json_schema(mode="validation")
        (OUT / filename).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(f"Exported {len(MODELS)} sourcing schemas to {OUT}")


if __name__ == "__main__":
    main()
