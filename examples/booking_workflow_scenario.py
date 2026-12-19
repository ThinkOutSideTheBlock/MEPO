"""In-memory booking state machine for the MEPO 0.1-F research prototype.

This module demonstrates the state transitions and end-to-end gating rules.
Production must persist transitions transactionally and protect holds with
atomic database constraints/locks.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

TERMINAL_STATES = {"owner_rejected", "payment_failed", "hold_expired", "cancelled", "rejected"}


def _dt(value: str | datetime) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


def begin_booking_flow(
    request: dict[str, Any],
    feasibility: dict[str, Any],
    asset: dict[str, Any],
    config: dict[str, Any],
) -> dict[str, Any]:
    """Create a temporary hold and enter the correct confirmation state."""
    request_id = str(request["booking_request_id"])
    asset_id = str(request["selected_asset_id"])
    if str(feasibility.get("selected_asset_id")) != asset_id:
        raise ValueError("Selected asset ID changed between request and feasibility result")
    if not feasibility.get("feasible"):
        return {
            "booking_id": f"BOOK-{request_id}", "booking_request_id": request_id,
            "selected_asset_id": asset_id, "ownership_type": asset["ownership_type"],
            "state": "rejected", "terminal": True, "hold_active": False,
            "logistics_tasks_generated": False, "feasibility_reasons": feasibility.get("reasons", []),
        }

    created = _dt(request.get("created_at", request["requested_start"]))
    ttl = int(config.get("marketplace", {}).get("temporary_hold_minutes", 15))
    if ttl <= 0:
        raise ValueError("temporary_hold_minutes must be positive")
    ownership = str(asset["ownership_type"])
    requires_owner = bool(feasibility.get("requires_owner_confirmation"))
    state = "temporary_hold"
    return {
        "booking_id": f"BOOK-{request_id}",
        "booking_request_id": request_id,
        "selected_asset_id": asset_id,
        "ownership_type": ownership,
        "customer_location_id": request["customer_location_id"],
        "requested_start": request["requested_start"],
        "requested_end": request["requested_end"],
        "delivery_window_start": request.get("delivery_window_start"),
        "delivery_window_end": request.get("delivery_window_end"),
        "state": state,
        "terminal": False,
        "hold_active": True,
        "hold_created_at": created.isoformat(),
        "hold_expires_at": (created + timedelta(minutes=ttl)).isoformat(),
        "requires_owner_confirmation": requires_owner,
        "logistics_tasks_generated": False,
        "selected_asset_immutable": True,
        "history": ["requested", "feasibility_passed", "temporary_hold"],
    }


def advance_booking(record: dict[str, Any], action: str, event_time: str | datetime) -> dict[str, Any]:
    """Apply one explicit booking-state event and enforce terminal invariants.

    Third-party owners enter a distinct ``owner_accepted`` state before payment
    is requested. Owned instant bookings can request payment directly from the
    temporary hold.
    """
    if record.get("terminal"):
        raise ValueError(f"Cannot transition terminal booking {record['booking_id']} from {record['state']}")
    now = _dt(event_time)
    expiry = _dt(record["hold_expires_at"]) if record.get("hold_expires_at") else None
    action = action.lower()

    if expiry is not None and now >= expiry and record["state"] not in {"confirmed", "delivered", "returned", "closed"}:
        action = "hold_expired"

    state = record["state"]
    if action == "owner_confirmation_requested":
        if state != "temporary_hold" or not record.get("requires_owner_confirmation"):
            raise ValueError("owner_confirmation_requested requires temporary_hold and owner confirmation")
        record["state"] = "owner_pending"
    elif action == "payment_requested":
        allowed_from_owned = state == "temporary_hold" and not record.get("requires_owner_confirmation")
        allowed_after_owner_acceptance = state == "owner_accepted" and record.get("requires_owner_confirmation")
        if not (allowed_from_owned or allowed_after_owner_acceptance):
            raise ValueError("payment_requested requires an owned temporary hold or an accepted third-party owner")
        record["state"] = "payment_pending"
    elif action == "owner_accepted":
        if state != "owner_pending":
            raise ValueError("owner_accepted is only valid from owner_pending")
        record["state"] = "owner_accepted"
    elif action == "owner_rejected":
        if state != "owner_pending":
            raise ValueError("owner_rejected is only valid from owner_pending")
        record["state"] = "owner_rejected"
    elif action == "payment_authorized":
        if state != "payment_pending":
            raise ValueError("payment_authorized is only valid from payment_pending")
        record["state"] = "payment_authorized"
    elif action == "booking_confirmed":
        if state != "payment_authorized":
            raise ValueError("booking_confirmed is only valid after payment authorization")
        record["state"] = "confirmed"
    elif action == "payment_failed":
        if state != "payment_pending":
            raise ValueError("payment_failed is only valid from payment_pending")
        record["state"] = "payment_failed"
    elif action == "hold_expired":
        if not record.get("hold_active"):
            raise ValueError("Cannot expire a booking without an active hold")
        record["state"] = "hold_expired"
    elif action == "cancelled":
        record["state"] = "cancelled"
    else:
        raise ValueError(f"Unsupported booking action: {action}")

    record.setdefault("history", []).append(record["state"])
    if record["state"] in TERMINAL_STATES:
        record["terminal"] = True
        record["hold_active"] = False
        record["logistics_tasks_generated"] = False
    elif record["state"] == "confirmed":
        # The temporary hold becomes a confirmed asset reservation. It is no
        # longer a temporary hold, but the asset remains unavailable via the
        # confirmed booking record.
        record["hold_active"] = False
        record["confirmed_at"] = now.isoformat()
    return record


def _minute_of_day(value: str | None) -> int | None:
    if not value:
        return None
    dt = datetime.fromisoformat(str(value))
    return dt.hour * 60 + dt.minute


def to_confirmed_rental(record: dict[str, Any]) -> dict[str, Any]:
    """Map a confirmed booking to the task-generator rental schema."""
    if record.get("state") != "confirmed":
        raise ValueError("Only confirmed bookings can become confirmed rentals")
    return {
        "booking_id": record["booking_id"],
        "asset_id": record["selected_asset_id"],
        "customer_location_id": record["customer_location_id"],
        "rental_start": record["requested_start"],
        "rental_end": record["requested_end"],
        "status": "confirmed",
        "delivery_window_start": record.get("delivery_window_start"),
        "delivery_window_end": record.get("delivery_window_end"),
        "delivery_earliest_min": _minute_of_day(record.get("delivery_window_start")),
        "delivery_latest_min": _minute_of_day(record.get("delivery_window_end")),
    }


def mark_logistics_tasks_generated(record: dict[str, Any], tasks: list[dict[str, Any]]) -> None:
    """Mark task generation only after confirmation and non-empty task output."""
    if record.get("state") != "confirmed":
        raise ValueError("Logistics tasks may only be generated for confirmed bookings")
    if not tasks:
        raise ValueError("No logistics tasks were generated for the requested planning date")
    if any(task.get("booking_id") != record["booking_id"] for task in tasks):
        raise ValueError("Generated task booking_id does not match confirmed booking")
    record["logistics_tasks_generated"] = True
    record.setdefault("history", []).append("logistics_tasks_generated")
