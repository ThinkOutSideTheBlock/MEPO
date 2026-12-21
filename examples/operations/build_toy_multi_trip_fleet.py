"""Build a synthetic multi-category scenario requiring two trips by one vehicle."""
from __future__ import annotations

from pathlib import Path

from examples.operations.build_toy_multi_category_integrated import build_scenario
from mepo.operations.integrated import IntegratedOperationsScenario


def build_multi_trip_scenario() -> IntegratedOperationsScenario:
    payload = build_scenario().model_dump(mode="json")
    payload.update({
        "scenario_id": "synthetic_two_trip_shared_vehicle_0_17",
        "max_moves_per_route": 1,
        "max_trips_per_vehicle_period": 2,
        "max_trip_schedule_columns_per_vehicle_period": 100,
    })
    payload["vehicles"][0]["depot_turnaround_min"] = 30.0
    payload["vehicles"][0]["driver_rest_between_trips_min"] = 15.0
    payload["data_provenance_note"] = (
        "Synthetic two-trip mixed-category fleet fixture. Two category-specific assets are moved "
        "by one vehicle in two sequential depot-to-depot trips. Not observed fleet, travel or cost data."
    )
    return IntegratedOperationsScenario.model_validate(payload)


def main() -> None:
    scenario = build_multi_trip_scenario()
    output = Path("data/synthetic/integrated/integrated_operations_scenario_0_17_multi_trip.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {output}; categories={len(scenario.equipment_categories)}; "
        f"vehicles={len(scenario.vehicles)}; max_trips={scenario.max_trips_per_vehicle_period}; provenance=synthetic"
    )


if __name__ == "__main__":
    main()
