"""Deterministic booking feasibility checks for customer-selected listings.

This module does not choose a different asset for the customer. It only checks
whether the exact selected asset can be reserved under the configured rules.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from math import hypot
from typing import Any
from math import isfinite

from mepo.schemas import BookingCalendarRecord, build_run_metadata


def _dt(value: str | datetime) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


def _distance_km(loc_a: dict[str, Any], loc_b: dict[str, Any]) -> float:
    return hypot(float(loc_a["x_km"]) - float(loc_b["x_km"]),
                 float(loc_a["y_km"]) - float(loc_b["y_km"]))


def evaluate_booking_request(
    request: dict[str, Any],
    assets: dict[str, dict[str, Any]],
    owners: dict[str, dict[str, Any]],
    locations: dict[str, dict[str, Any]],
    existing_bookings: list[dict[str, Any]],
    config: dict[str, Any],
    availability_blocks: list[dict[str, Any]] | None = None,
    evaluation_time: str | datetime | None = None,
) -> dict[str, Any]:
    """Evaluate one booking request against the exact selected asset.

    Returns a structured result with `feasible`, `reasons`, owner confirmation
    requirements and a transparent direct-travel estimate.
    """
    reasons: list[str] = []
    asset_id = str(request["selected_asset_id"])
    asset = assets.get(asset_id)
    if asset is None:
        return {
            "booking_request_id": request.get("booking_request_id"),
            "selected_asset_id": asset_id,
            "feasible": False,
            "reasons": ["selected_asset_not_found"],
            "requires_owner_confirmation": None,
            "estimated_direct_travel_min": None,
            "run_metadata": build_run_metadata(
                "selected_asset_booking_feasibility",
                "asset_level_checks_only_not_fleet_routing_or_booking_confirmation",
                ["customer-selected asset is immutable", "eligibility conditions are hard gates"],
                ["no transactional concurrency control", "direct travel estimate is informational only"],
                input_payload=request,
                config_payload=config,
            ),
        }

    owner = owners.get(str(asset["owner_id"]))
    if owner is None or str(owner.get("active", "1")) not in {"1", "True", "true"}:
        reasons.append("owner_missing_or_inactive")
    elif owner.get("verification_status") != "verified":
        reasons.append("owner_not_verified")

    if asset.get("verification_status") != "verified":
        reasons.append("asset_not_verified")
    operational_state = str(asset.get("operational_status", "unknown")).lower()
    hard_blocked_states = {"maintenance", "quarantine", "cleaning", "inspection", "retired", "out_of_service"}
    calendar_managed_states = {"available", "reserved", "rented"}
    if operational_state in hard_blocked_states:
        reasons.append("asset_not_operationally_available")
    elif operational_state not in calendar_managed_states:
        reasons.append("asset_operational_state_unknown")

    required = str(request.get("required_capability", "")).strip()
    tags = {x.strip() for x in str(asset.get("capability_tags", "")).split(";") if x.strip()}
    if required and required not in tags:
        reasons.append("technical_capability_mismatch")

    start = _dt(request["requested_start"])
    end = _dt(request["requested_end"])
    if end <= start:
        reasons.append("invalid_rental_interval")

    booking_cfg = config.get("booking", {})
    created_at = _dt(request.get("created_at", start.isoformat()))
    min_notice_raw = booking_cfg.get("minimum_notice_minutes", 0)
    if isinstance(min_notice_raw, bool) or int(min_notice_raw) != float(min_notice_raw) or int(min_notice_raw) < 0:
        raise ValueError("minimum_notice_minutes must be a non-negative integer")
    min_notice = int(min_notice_raw)
    if (start - created_at).total_seconds() / 60 < min_notice:
        reasons.append("insufficient_booking_notice")

    # Occupancy uses half-open intervals [start, end). Post-rental processing
    # protects cleaning/inspection after the booking; pre-start buffer protects
    # dispatch readiness before the requested rental start. The current
    # synthetic policy deliberately defaults pre-start buffer to zero.
    pre_start_raw = asset.get(
        "pre_start_buffer_hours", booking_cfg.get("pre_start_buffer_hours_default", 0.0)
    )
    post_rental_raw = asset.get(
        "prep_buffer_hours", booking_cfg.get("post_rental_buffer_hours_default", 0.0)
    )
    if isinstance(pre_start_raw, bool) or isinstance(post_rental_raw, bool):
        raise ValueError("Booking buffers must be numeric, not boolean")
    pre_start_hours = float(pre_start_raw)
    post_rental_hours = float(post_rental_raw)
    if (not isfinite(pre_start_hours) or not isfinite(post_rental_hours)
            or pre_start_hours < 0 or post_rental_hours < 0):
        raise ValueError(f"Booking buffers must be finite and non-negative for asset {asset_id}")
    candidate_start = start - timedelta(hours=pre_start_hours)
    candidate_end = end + timedelta(hours=post_rental_hours)
    if end > start:
        for block in (availability_blocks or []):
            if str(block.get("asset_id")) != asset_id:
                continue
            if str(block.get("active", "1")) not in {"1", "True", "true"}:
                continue
            block_start = _dt(block["start"])
            block_end = _dt(block["end"])
            if candidate_start < block_end and block_start < candidate_end:
                reasons.append(f"asset_availability_block:{block.get('block_id', 'unknown')}")
                break
        for booked_raw in existing_bookings:
            booked_contract = BookingCalendarRecord.model_validate(booked_raw)
            booked = booked_contract.model_dump()
            if str(booked.get("asset_id")) != asset_id:
                continue
            booked_status = str(booked["status"])
            active_states = {
                "confirmed", "in_progress", "pending_hold",
                "awaiting_owner_confirmation", "owner_pending",
                "payment_pending", "payment_authorized",
            }
            if booked_status not in active_states:
                continue
            # Provisional states must have an explicit expiry and a model-time
            # reference; never let an unclocked hold block inventory forever.
            provisional_states = {
                "pending_hold", "awaiting_owner_confirmation", "owner_pending",
                "payment_pending", "payment_authorized",
            }
            if booked_status in provisional_states:
                if evaluation_time is None:
                    raise ValueError(
                        f"evaluation_time is required to evaluate provisional booking {booked.get('booking_id')}"
                    )
                if _dt(booked["hold_expires_at"]) <= _dt(evaluation_time):
                    continue
            booked_pre_raw = booked.get("pre_start_buffer_hours")
            booked_post_raw = booked.get("post_rental_buffer_hours")
            booked_pre = float(pre_start_hours if booked_pre_raw is None else booked_pre_raw)
            booked_post = float(post_rental_hours if booked_post_raw is None else booked_post_raw)
            if (not isfinite(booked_pre) or not isfinite(booked_post)
                    or booked_pre < 0 or booked_post < 0):
                raise ValueError(f"Existing booking buffers must be finite and non-negative: {booked.get('booking_id')}")
            booked_start = _dt(booked["start"]) - timedelta(hours=booked_pre)
            booked_end = _dt(booked["end"]) + timedelta(hours=booked_post)
            # Half-open intervals: touching endpoints are not an overlap.
            if candidate_start < booked_end and booked_start < candidate_end:
                reasons.append(f"asset_calendar_conflict:{booked.get('booking_id', 'unknown')}")
                break

    travel_min = None
    loc_id = str(request.get("customer_location_id", ""))
    origin = locations.get(str(asset.get("location_id", "")))
    destination = locations.get(loc_id)
    if origin is None or destination is None:
        reasons.append("origin_or_customer_location_missing")
    else:
        logistics_cfg = config.get("logistics", {})
        speed_raw = logistics_cfg.get("average_vehicle_speed_kmh", 25.0)
        if isinstance(speed_raw, bool):
            raise ValueError("average_vehicle_speed_kmh must be numeric, not boolean")
        speed = float(speed_raw)
        if not isfinite(speed) or speed <= 0:
            raise ValueError("average_vehicle_speed_kmh must be finite and positive")
        distance = _distance_km(origin, destination)
        travel_min = distance / speed * 60.0
        # This is an informational lower-bound estimate only. A delivery
        # arrival window does not define the driver's departure time; the full
        # fleet VRPTW is the authoritative delivery-feasibility check.

    marketplace_cfg = config.get("marketplace", {})
    owner_confirmation = False
    if asset.get("ownership_type") == "third_party":
        owner_confirmation = bool(marketplace_cfg.get("owner_confirmation_required_for_third_party", True))
    elif asset.get("ownership_type") == "owned":
        owner_confirmation = not bool(marketplace_cfg.get("instant_booking_allowed_for_owned", True))
    else:
        reasons.append("unknown_asset_ownership_type")

    return {
        "booking_request_id": request.get("booking_request_id"),
        "selected_asset_id": asset_id,
        "feasible": len(reasons) == 0,
        "reasons": reasons,
        "requires_owner_confirmation": owner_confirmation if not reasons else None,
        "next_status": (
            "awaiting_owner_confirmation" if owner_confirmation else "eligible_for_booking_hold"
        ) if not reasons else "rejected_or_needs_resolution",
        "estimated_direct_travel_min": round(travel_min, 1) if travel_min is not None else None,
        "run_metadata": build_run_metadata(
            "selected_asset_booking_feasibility",
            "asset_level_checks_only_not_fleet_routing_or_booking_confirmation",
            ["customer-selected asset is immutable", "eligibility conditions are hard gates"],
            ["no transactional concurrency control", "direct travel estimate is informational only"],
            input_payload={"request": request, "asset": asset, "existing_bookings": existing_bookings,
                           "availability_blocks": availability_blocks or []},
            config_payload=config,
        ),
    }


def evaluate_batch(
    requests: list[dict[str, Any]],
    assets: dict[str, dict[str, Any]],
    owners: dict[str, dict[str, Any]],
    locations: dict[str, dict[str, Any]],
    existing_bookings: list[dict[str, Any]],
    config: dict[str, Any],
    reserve_feasible_in_batch: bool = True,
    availability_blocks: list[dict[str, Any]] | None = None,
    evaluation_time: str | datetime | None = None,
) -> list[dict[str, Any]]:
    """Evaluate a deterministic batch in created_at/request order.

    If `reserve_feasible_in_batch` is True, a feasible earlier request creates
    a provisional in-batch hold so a later request cannot take the same asset
    for an overlapping interval. Production must implement this atomically in
    the database with an expiring hold and concurrency control.
    """
    working_bookings = [dict(x) for x in existing_bookings]
    ordered = sorted(requests, key=lambda x: (_dt(x.get("created_at", x["requested_start"])),
                                               str(x.get("booking_request_id", ""))))
    results = []
    for request in ordered:
        # For historical replay, request.created_at is the simulated clock.
        # For live evaluation, pass an explicit offset-aware or local timestamp.
        request_eval_time = evaluation_time if evaluation_time is not None else request.get("created_at", request["requested_start"])
        result = evaluate_booking_request(request, assets, owners, locations, working_bookings, config,
                                          availability_blocks=availability_blocks,
                                          evaluation_time=request_eval_time)
        results.append(result)
        if result["feasible"] and reserve_feasible_in_batch:
            created_at = _dt(request_eval_time)
            hold_minutes = int(config.get("marketplace", {}).get("temporary_hold_minutes", 15))
            working_bookings.append({
                "booking_id": f"HOLD-{request.get('booking_request_id')}",
                "asset_id": request["selected_asset_id"],
                "start": request["requested_start"],
                "end": request["requested_end"],
                "pre_start_buffer_hours": float(assets[str(request["selected_asset_id"])].get(
                    "pre_start_buffer_hours", config.get("booking", {}).get("pre_start_buffer_hours_default", 0.0)
                )),
                "post_rental_buffer_hours": float(assets[str(request["selected_asset_id"])].get(
                    "prep_buffer_hours", config.get("booking", {}).get("post_rental_buffer_hours_default", 0.0)
                )),
                "status": "pending_hold",
                "hold_expires_at": (created_at + timedelta(minutes=hold_minutes)).isoformat(),
            })
    return results
