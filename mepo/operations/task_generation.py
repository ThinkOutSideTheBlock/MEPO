"""Generate daily logistics tasks from confirmed rental records and assets."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any
from math import isfinite

from mepo.schemas import LocationInput, RentalTaskInput, RouteTaskInput


def _date(value: str) -> date:
    return datetime.fromisoformat(str(value)).date()


def _location_fields(location_id: str, locations: dict[str, dict[str, Any]]) -> dict[str, Any]:
    location = locations.get(location_id)
    if location is None:
        raise KeyError(f"Location not found: {location_id}")
    return LocationInput(location_id=location_id, x_km=location["x_km"],
                         y_km=location["y_km"]).model_dump()


def _asset_vehicle_load_units(asset: dict[str, Any], rental: dict[str, Any]) -> float:
    """Return the physical vehicle-capacity demand for this rented asset.

    Prefer an explicit rental override, then asset.vehicle_load_units. The old
    asset.capacity_units column is accepted only as a documented legacy fallback.
    """
    value = rental.get("route_load_units")
    if value in (None, ""):
        value = asset.get("vehicle_load_units")
    if value in (None, ""):
        value = asset.get("capacity_units")
    if value in (None, ""):
        raise ValueError(f"Asset {asset.get('asset_id')} has no vehicle_load_units")
    if isinstance(value, bool):
        raise ValueError(f"Asset {asset.get('asset_id')} vehicle load must be numeric, not boolean")
    units = float(value)
    if not isfinite(units) or units <= 0:
        raise ValueError(f"Asset {asset.get('asset_id')} vehicle load must be finite and positive")
    return units


def generate_daily_tasks(
    confirmed_rentals: list[dict[str, Any]],
    assets: dict[str, dict[str, Any]],
    locations: dict[str, dict[str, Any]],
    planning_date: str,
) -> list[dict[str, Any]]:
    """Convert only confirmed rentals due on planning_date into paired tasks.

    Delivery day: source pickup (+load) -> customer delivery (-load).
    Return day: customer pickup (+load) -> supplier/depot return (-load).

    Delivery and return pairs have different IDs and are planned independently
    on their respective dates. A vehicle is not bound to the asset throughout
    the rental period.
    """
    day = date.fromisoformat(planning_date)
    tasks: list[dict[str, Any]] = []

    for rental_raw in confirmed_rentals:
        # Status is a mandatory data contract. Missing status must never be
        # interpreted as confirmation by default.
        rental_contract = RentalTaskInput.model_validate(rental_raw)
        rental = rental_contract.model_dump()
        if rental["status"] != "confirmed":
            continue
        booking_id = str(rental["booking_id"])
        asset_id = str(rental["asset_id"])
        asset = assets.get(asset_id)
        if asset is None:
            raise KeyError(f"Asset not found for confirmed rental {booking_id}: {asset_id}")
        if str(asset.get("verification_status", "")) != "verified":
            raise ValueError(f"Cannot generate logistics tasks for unverified asset {asset_id}")
        customer_location_id = str(rental["customer_location_id"])
        return_location_id = str(rental.get("return_location_id") or asset["location_id"])
        load_units = _asset_vehicle_load_units(asset, rental)

        if _date(rental["rental_start"]) == day:
            pair_id = f"{booking_id}-DELIVERY"
            common = {"booking_id": booking_id, "pair_id": pair_id}
            tasks.append({
                "task_id": f"{booking_id}-SOURCE-PICKUP", "task_type": "supplier_pickup",
                **_location_fields(str(asset["location_id"]), locations),
                "service_min": rental.get("source_pickup_service_min", 15),
                "earliest_min": rental.get("source_pickup_earliest_min", 480),
                "latest_min": rental.get("source_pickup_latest_min", 630),
                "load_units": load_units, "load_delta": load_units,
                "pair_role": "pickup", **common,
            })
            tasks.append({
                "task_id": f"{booking_id}-CUSTOMER-DELIVERY", "task_type": "customer_delivery",
                **_location_fields(customer_location_id, locations),
                "service_min": rental.get("delivery_service_min", 20),
                "earliest_min": rental.get("delivery_earliest_min", 540),
                "latest_min": rental.get("delivery_latest_min", 720),
                "load_units": load_units, "load_delta": -load_units,
                "pair_role": "delivery", **common,
            })

        if _date(rental["rental_end"]) == day:
            pair_id = f"{booking_id}-RETURN"
            common = {"booking_id": booking_id, "pair_id": pair_id}
            tasks.append({
                "task_id": f"{booking_id}-CUSTOMER-PICKUP", "task_type": "customer_pickup",
                **_location_fields(customer_location_id, locations),
                "service_min": rental.get("customer_pickup_service_min", 15),
                "earliest_min": rental.get("customer_pickup_earliest_min", 540),
                "latest_min": rental.get("customer_pickup_latest_min", 840),
                "load_units": load_units, "load_delta": load_units,
                "pair_role": "pickup", **common,
            })
            tasks.append({
                "task_id": f"{booking_id}-ASSET-RETURN", "task_type": "supplier_return",
                **_location_fields(return_location_id, locations),
                "service_min": rental.get("asset_return_service_min", 10),
                "earliest_min": rental.get("asset_return_earliest_min", 630),
                "latest_min": rental.get("asset_return_latest_min", 960),
                "load_units": load_units, "load_delta": -load_units,
                "pair_role": "delivery", **common,
            })

    # Validate all generated task records against the same canonical route contract.
    return [RouteTaskInput.model_validate(task).model_dump() for task in tasks]
