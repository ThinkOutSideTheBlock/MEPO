"""Build a synthetic 0.15 integrated scenario with a heterogeneous fleet."""
from __future__ import annotations

import json
from pathlib import Path

from examples.operations.build_toy_integrated_operations import build_scenario
from mepo.operations.integrated import IntegratedOperationsScenario


def build_heterogeneous_scenario() -> IntegratedOperationsScenario:
    payload = build_scenario().model_dump(mode="json")
    payload["scenario_id"] = "synthetic_integrated_heterogeneous_fleet_0_15"
    payload["vehicles"] = [
        {
            "vehicle_id": "SMALL-VAN", "capacity_units": 0.5,
            "shift_start_min": 480, "shift_end_min": 1080,
            "fixed_activation_cost_toman": 1000,
            "cost_per_km_toman": 1000,
            "driver_cost_per_hour_toman": 1000,
        },
        {
            "vehicle_id": "LARGE-VAN", "capacity_units": 2.0,
            "shift_start_min": 480, "shift_end_min": 1080,
            "fixed_activation_cost_toman": 100000,
            "cost_per_km_toman": 10000,
            "driver_cost_per_hour_toman": 50000,
        },
    ]
    payload["data_provenance_note"] = (
        "Synthetic heterogeneous-fleet fixture; the small vehicle cannot carry the asset. "
        "Not observed fleet or cost data."
    )
    return IntegratedOperationsScenario.model_validate(payload)


def main() -> None:
    scenario = build_heterogeneous_scenario()
    path = Path("data/synthetic/integrated/integrated_heterogeneous_fleet_0_15.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(scenario.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
