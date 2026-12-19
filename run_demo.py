from __future__ import annotations

import csv
import json
from pathlib import Path

from mepo.core.booking import evaluate_batch
from examples.booking_workflow_scenario import (
    advance_booking, begin_booking_flow, mark_logistics_tasks_generated, to_confirmed_rental,
)
from mepo.economics.finance import calculate_transaction_economics
from mepo.economics.pricing import quote_listing, validate_owned_rate_card
from mepo.operations.routing import solve_vrptw
from mepo.operations.task_generation import generate_daily_tasks
from mepo.schemas import build_run_metadata, validate_scenario_config

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "synthetic"


def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _minute_of_day(value):
    if not value:
        return None
    from datetime import datetime
    dt = datetime.fromisoformat(value)
    return dt.hour * 60 + dt.minute


def _workflow_demo(request_id, requests_by_id, booking_results_by_id, assets, config):
    """Run an explicit synthetic owner/payment confirmation path for one request."""
    request = requests_by_id[request_id]
    result = booking_results_by_id[request_id]
    asset = assets[str(request["selected_asset_id"])]
    record = begin_booking_flow(request, result, asset, config)
    from datetime import datetime, timedelta
    t = datetime.fromisoformat(request["created_at"])
    if record.get("requires_owner_confirmation"):
        record = advance_booking(record, "owner_confirmation_requested", t + timedelta(seconds=10))
        record = advance_booking(record, "owner_accepted", t + timedelta(minutes=1))
        record = advance_booking(record, "payment_requested", t + timedelta(minutes=1, seconds=30))
    else:
        record = advance_booking(record, "payment_requested", t + timedelta(seconds=10))
    record = advance_booking(record, "payment_authorized", t + timedelta(minutes=2))
    record = advance_booking(record, "booking_confirmed", t + timedelta(minutes=2, seconds=5))
    return record


def main():
    config = json.loads((ROOT / "config" / "scenario.json").read_text(encoding="utf-8"))
    config_validation = validate_scenario_config(config)
    owners_list = read_csv("owners.csv")
    for row in owners_list:
        row["active"] = int(row["active"])
    owners = {r["owner_id"]: r for r in owners_list}

    assets_list = read_csv("assets.csv")
    for row in assets_list:
        row["capacity_units"] = float(row["capacity_units"])
        row["vehicle_load_units"] = float(row.get("vehicle_load_units") or row["capacity_units"])
        row["prep_buffer_hours"] = float(row["prep_buffer_hours"])
        row["pre_start_buffer_hours"] = float(row.get("pre_start_buffer_hours") or 0.0)
    assets = {r["asset_id"]: r for r in assets_list}

    locations_list = read_csv("locations.csv")
    for row in locations_list:
        row["x_km"] = float(row["x_km"])
        row["y_km"] = float(row["y_km"])
    locations = {r["location_id"]: r for r in locations_list}

    existing = read_csv("existing_bookings.csv")
    availability_blocks = read_csv("availability_blocks.csv")
    requests = read_csv("booking_requests.csv")
    booking_results = evaluate_batch(requests, assets, owners, locations, existing, config,
                                     availability_blocks=availability_blocks)
    feasible = [r for r in booking_results if r["feasible"]]
    print("BOOKING FEASIBILITY")
    print(f"Requests evaluated: {len(booking_results)}")
    print(f"Feasible selected listings: {len(feasible)}")
    print(f"Needs resolution / rejected: {len(booking_results) - len(feasible)}")
    for row in booking_results:
        if not row["feasible"]:
            print(f"  {row['booking_request_id']}: {', '.join(row['reasons'])}")

    rate_card_validation = validate_owned_rate_card(config, max_days=60)
    print("Rate-card validation:", rate_card_validation)

    # Explicit end-to-end booking workflow fixtures: one 1P instant booking
    # and one 3P owner-confirmation booking. These records feed task generation.
    requests_by_id = {r["booking_request_id"]: r for r in requests}
    booking_results_by_id = {r["booking_request_id"]: r for r in booking_results}
    workflow_bookings = []
    for request_id in ("REQ-001", "REQ-003"):
        record = _workflow_demo(request_id, requests_by_id, booking_results_by_id, assets, config)
        workflow_bookings.append(record)
    workflow_confirmed = [to_confirmed_rental(r) for r in workflow_bookings if r["state"] == "confirmed"]

    # Example owned quote and third-party quote, using synthetic data.
    owned_quote = quote_listing(assets["AST-001"], 5, "central", config)
    third_party_quote = quote_listing(assets["AST-002"], 5, "east", config)
    commission_rate = config["marketplace"]["commission_rates_by_category"]["bilirubin_device"]
    financial_policy = config["financial_policy"]
    payment_rate = float(financial_policy["payment_processor_fee_rate"])
    delivery_fee = 100000
    third_party_payment_base = third_party_quote["equipment_rental_amount_toman"] + delivery_fee
    owned_payment_base = owned_quote["equipment_rental_amount_toman"] + delivery_fee
    third_party_finance = calculate_transaction_economics(
        ownership_type="third_party",
        equipment_rental_amount_toman=third_party_quote["equipment_rental_amount_toman"],
        commission_rate=commission_rate,
        delivery_fee_collected_toman=delivery_fee,
        delivery_cost_toman=85000,
        payment_cost_rate=payment_rate,
        payment_fee_base_toman=third_party_payment_base,
        support_cost_toman=8000, maintenance_cost_toman=0, capital_cost_toman=0,
        expected_risk_cost_toman=0, refundable_deposit_toman=1000000,
        financial_policy=financial_policy,
    )
    owned_finance = calculate_transaction_economics(
        ownership_type="owned",
        equipment_rental_amount_toman=owned_quote["equipment_rental_amount_toman"],
        commission_rate=commission_rate,
        delivery_fee_collected_toman=delivery_fee,
        delivery_cost_toman=85000,
        payment_cost_rate=payment_rate,
        payment_fee_base_toman=owned_payment_base,
        support_cost_toman=8000,
        maintenance_cost_toman=25000,
        capital_cost_toman=30000, expected_risk_cost_toman=0,
        refundable_deposit_toman=1000000,
        financial_policy=financial_policy,
    )
    print("\nEXAMPLE QUOTES / UNIT ECONOMICS (synthetic Toman values)")
    print("Owned quote:", int(owned_quote["equipment_rental_amount_toman"]))
    print("Third-party quote:", int(third_party_quote["equipment_rental_amount_toman"]))
    print("Third-party illustrative management contribution:", int(third_party_finance["platform_contribution_toman"]))
    print("Owned illustrative management contribution:", int(owned_finance["platform_contribution_toman"]))
    print("WARNING: these figures are not economically comparable; owned-asset lifecycle costs are incomplete.")

    confirmed_rentals = read_csv("confirmed_rentals.csv")
    planning_date = config["logistics"]["planning_date"]
    tasks = generate_daily_tasks(confirmed_rentals, assets, locations, planning_date)
    generated_path = ROOT / "outputs" / "generated_logistics_tasks.csv"
    generated_path.parent.mkdir(exist_ok=True)
    with generated_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(tasks[0].keys()))
        writer.writeheader(); writer.writerows(tasks)
    print(f"\nLOGISTICS TASK GENERATION — {planning_date}")
    print(f"Confirmed rentals converted to daily tasks: {len(tasks)} tasks")

    vehicles = read_csv("vehicles.csv")
    for row in vehicles:
        for field in ["capacity_units", "fixed_activation_cost_toman", "cost_per_km_toman", "driver_cost_per_hour_toman"]:
            row[field] = float(row[field])
        for field in ["shift_start_min", "shift_end_min"]:
            row[field] = int(row[field])

    route = solve_vrptw(tasks, vehicles, locations[config["logistics"]["planning_depot_location_id"]], config)

    # End-to-end task generation from the explicit confirmed booking state machine.
    e2e_tasks_by_date = {}
    workflow_planning_days = sorted({
        value[:10]
        for rental in workflow_confirmed
        for value in (rental["rental_start"], rental["rental_end"])
    })
    for day in workflow_planning_days:
        day_tasks = generate_daily_tasks(workflow_confirmed, assets, locations, day)
        e2e_tasks_by_date[day] = day_tasks
        for record in workflow_bookings:
            if record["state"] == "confirmed" and record["requested_start"][:10] == day:
                own_tasks = [t for t in day_tasks if t["booking_id"] == record["booking_id"]]
                if own_tasks:
                    mark_logistics_tasks_generated(record, own_tasks)

    e2e_routes_by_date = {}
    for day, day_tasks in e2e_tasks_by_date.items():
        day_route = solve_vrptw(day_tasks, vehicles,
                                locations[config["logistics"]["planning_depot_location_id"]], config)
        e2e_routes_by_date[day] = {
            "status": day_route.status,
            "objective_toman": day_route.objective_toman,
            "solver_gap": day_route.solver_gap,
            "diagnostics": day_route.diagnostics,
            "run_metadata": day_route.run_metadata,
            "routes": day_route.routes,
            "tasks": day_tasks,
        }

    print("\nLOGISTICS VRPTW")
    print("Status:", route.status)
    print("Solver message:", route.message)
    print("Objective (Toman):", round(route.objective_toman or 0, 2))
    print("MILP gap:", route.solver_gap)
    for r in route.routes:
        print(f"  {r['vehicle_id']}: {len(r['stops'])} stops, {r['total_distance_km']} km, {r['total_travel_min']} min")
        print("   -> " + " -> ".join(s["task_id"] for s in r["stops"]))

    outputs = ROOT / "outputs"
    outputs.mkdir(exist_ok=True)
    payload = {
        "booking_results": booking_results,
        "config_validation": config_validation,
        "rate_card_validation": rate_card_validation,
        "booking_workflow": workflow_bookings,
        "workflow_confirmed_rentals": workflow_confirmed,
        "end_to_end_pipeline": {
            "tasks_by_planning_date": e2e_tasks_by_date,
            "routes_by_planning_date": e2e_routes_by_date,
        },
        "owned_quote_example": owned_quote,
        "third_party_quote_example": third_party_quote,
        "owned_finance_example": owned_finance,
        "third_party_finance_example": third_party_finance,
        "model_run_metadata": {
            "booking_feasibility": booking_results[0].get("run_metadata") if booking_results else None,
            "owned_pricing": owned_quote.get("run_metadata"),
            "third_party_pricing": third_party_quote.get("run_metadata"),
            "owned_finance": owned_finance.get("run_metadata"),
            "third_party_finance": third_party_finance.get("run_metadata"),
            "routing": route.run_metadata,
            "task_generation": build_run_metadata(
                "confirmed_rental_to_daily_logistics_task_transformation",
                "deterministic_record_transformation_not_optimization",
                ["only explicitly confirmed rentals are transformed", "each task has fixed load_units and signed load_delta"],
                ["does not coordinate multi-day routes across a rental lifecycle"],
                input_payload={"confirmed_rentals": confirmed_rentals, "generated_tasks": tasks,
                               "planning_date": planning_date},
                config_payload=config,
            ),
        },
        "economic_comparison_valid": False,
        "economic_comparison_warning": "1P lifecycle inputs are incomplete; 1P vs 3P contribution values are illustrative arithmetic only, not an investment comparison.",
        "routing": {
            "status": route.status,
            "message": route.message,
            "objective_toman": route.objective_toman,
            "solver_gap": route.solver_gap,
            "diagnostics": route.diagnostics,
            "run_metadata": route.run_metadata,
            "routes": route.routes,
            "generated_tasks": tasks,
            "planning_date": planning_date,
        },
    }
    (outputs / "demo_results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {outputs / 'demo_results.json'}")


if __name__ == "__main__":
    main()
