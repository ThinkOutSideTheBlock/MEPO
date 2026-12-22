"""Reproducible discrete-event simulator for the MEPO 0.13 research kernel."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import heapq
import json
import math
from typing import Any

import numpy as np

from mepo.simulation.contracts import (
    EventSimulationConfig,
    MetricSummary,
    PolicyComparisonReport,
    ReplicationResult,
    SimulationRunReport,
    SYNTHETIC_ASSET_ID_PREFIX,
)

MODEL_NAME = "medical_equipment_marketplace_discrete_event_simulation"
MODEL_VERSION = "0.21.0"

LIMITATIONS = [
    "Demand arrivals use a piecewise-constant hourly/weekday Poisson profile; temporal correlation and burst clustering are not modelled.",
    "Customer choice is a reduced-form probability over pre-specified listings; the model does not reconstruct unshown alternatives.",
    "Cross-listing physical-asset identity and owner-wide capacity are enforced, but asset transfers between locations and listing eligibility changes are not modelled.",
    "Owner capacity is a fixed concurrent-unit ceiling across the owner's third-party listings; owners do not strategically reprice or learn.",
    "Delivery delay is sampled exogenously; road routing, vehicle schedules and time-dependent traffic are not simulated.",
    "Listings may use a bounded empirical Kaplan-Meier duration curve. Residual survival mass at the observed support is treated as right-censored through the simulation horizon; no tail extrapolation is made.",
    "Temporal arrival profiles may be calibrated from explicit exposure hours; hour-by-weekday interactions, seasonality and burst arrivals remain outside the current model.",
    "Cross-zone asset moves can be pre-scheduled on fixed zone lanes; asset lock, pickup/departure and service-complete arrival times can be imported from the 0.13 vehicle-routing adapter, but live dispatch, congestion and transfer failure uncertainty are not optimized.",
    "Geographic rebalancing optimization uses aggregate interchangeable units; physical IDs are assigned by the separate analyst-approved 0.13 asset-level vehicle-routing adapter.",
    "Contribution uses the management-accounting unit formula; taxes, refunds, deposits, working capital and full cash settlement are excluded.",
    "In-rental equipment failures are generated only for physical assets with an explicit AssetReliabilityPolicy; assets without a policy have no simulated failures.",
    "Failure intensity is a constant-rate exponential process over rental operating hours; failures while idle, age-dependent hazards, degradation and common-cause failures are not modelled.",
    "A failed rental remains attached to its selected physical asset; the model records service interruption and repair but never silently substitutes another Listing or asset.",
    "Corrective repair response delay, repair duration and cost bearer are explicit policy inputs; repair completion during a rental restores service, while completion after return extends the asset/owner capacity block.",
    "Corrective repair cost is reported separately from platform contribution; statutory accounting, insurance recovery, customer compensation and causal repair effectiveness are not modelled.",
    "Scheduled preventive-maintenance windows reserve an asset only when the window starts and the asset is idle; occupied/in-transit assets cause the window to be marked missed, with no automatic rescheduling.",
    "Preventive-maintenance windows are deterministic and imported from an upstream planner; the event engine does not optimize maintenance crew capacity or predict future rental conflicts.",
    "This is an analytical simulator, not a live reservation, payment, owner-contact or dispatch system.",
]


@dataclass(order=True)
class _Event:
    time_hours: float
    priority: int
    sequence: int
    event_type: str = field(compare=False)
    request_id: str | None = field(compare=False, default=None)
    segment_id: str | None = field(compare=False, default=None)
    listing_id: str | None = field(compare=False, default=None)
    payload: dict[str, Any] = field(compare=False, default_factory=dict)


@dataclass
class _Request:
    request_id: str
    segment_id: str
    arrival_time: float
    requested_start: float
    status: str
    listing_id: str | None
    owner_id: str | None
    marks: dict[str, float | int]
    accepted_time: float | None = None
    delivered_time: float | None = None
    return_time: float | None = None
    unit_index: int | None = None
    asset_id: str | None = None
    owner_capacity_slot: int | None = None
    planned_duration_days: float | None = None
    operating_end_time: float | None = None
    post_return_service_hours: float = 0.0
    failure_count: int = 0
    repair_in_progress: bool = False
    repair_interruption_hours: float = 0.0
    repair_cost_toman: float = 0.0


def _stable_int(value: str) -> int:
    return int.from_bytes(hashlib.sha256(value.encode("utf-8")).digest()[:4], "big")


def _child_seed(base_seed: int, replication: int, stream_key: str) -> int:
    state = np.random.SeedSequence([base_seed, replication, _stable_int(stream_key)]).generate_state(1)
    return int(state[0])



def _input_hash(model: EventSimulationConfig) -> str:
    payload = json.dumps(model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _build_arrivals(model: EventSimulationConfig, replication: int) -> list[_Event]:
    """Generate arrivals from a piecewise-constant non-homogeneous Poisson process.

    Within each one-hour bin, the intensity is constant and arrival times are
    uniform conditional on the Poisson count. Multipliers are mean-normalized
    in the contract, preserving arrivals_per_day as the 24-hour/weekly average.
    """
    events: list[_Event] = []
    seq = 0
    horizon_hours = model.horizon_days * 24.0
    generated = 0
    for segment in sorted(model.segments, key=lambda x: x.segment_id):
        base_rate_per_hour = float(segment.arrivals_per_day) / 24.0
        if base_rate_per_hour <= 0:
            continue
        rng = np.random.default_rng(
            _child_seed(model.seed, replication, f"arrivals:{segment.segment_id}")
        )
        segment_times: list[float] = []
        for hour_index in range(int(math.ceil(horizon_hours))):
            day_index = hour_index // 24
            hour_of_day = hour_index % 24
            weekday_index = (int(segment.start_weekday_index) + day_index) % 7
            intensity = (
                base_rate_per_hour
                * float(segment.hourly_arrival_multipliers[hour_of_day])
                * float(segment.weekday_arrival_multipliers[weekday_index])
            )
            count = int(rng.poisson(intensity))
            if count:
                left = float(hour_index)
                right = min(left + 1.0, horizon_hours)
                segment_times.extend((left + rng.random(count) * (right - left)).tolist())
                generated += count
                if generated > model.max_generated_requests:
                    raise ValueError(
                        f"generated requests exceed max_generated_requests={model.max_generated_requests}; "
                        "reduce arrival rates/horizon or explicitly raise the safety limit"
                    )
        for index, time_hours in enumerate(sorted(segment_times), start=1):
            events.append(_Event(
                float(time_hours), 6, seq, "request_arrival",
                request_id=f"{segment.segment_id}-R{index:08d}",
                segment_id=segment.segment_id,
            ))
            seq += 1
    return events


def _unit_contribution(listing, payment_fee_rate: float) -> float:
    rent = float(listing.rental_amount_per_rental_toman)
    delivery = float(listing.delivery_fee_collected_toman)
    payment = payment_fee_rate * (rent + delivery)
    if listing.channel == "owned_listing":
        rental_revenue = rent
        commission_revenue = 0.0
    else:
        rental_revenue = 0.0
        commission_revenue = float(listing.commission_rate) * rent
    return (
        rental_revenue + commission_revenue + delivery - payment
        - float(listing.logistics_cost_per_rental_toman)
        - float(listing.platform_service_cost_per_rental_toman)
        - float(listing.expected_risk_cost_per_rental_toman)
    )


def _listing_asset_ids(listing) -> list[str]:
    if listing.physical_asset_ids:
        return list(listing.physical_asset_ids)
    return [
        f"{SYNTHETIC_ASSET_ID_PREFIX}{listing.listing_id}:{index + 1}"
        for index in range(listing.capacity_units)
    ]


def asset_identity_channel(model: EventSimulationConfig, asset_id: str) -> str:
    for listing in model.listings:
        if asset_id in _listing_asset_ids(listing):
            return listing.channel
    raise KeyError(asset_id)


def _simulate_replication(
    model: EventSimulationConfig,
    replication: int,
    *,
    capture_event_log: bool,
) -> ReplicationResult:
    horizon = model.horizon_days * 24.0
    segments = {x.segment_id: x for x in model.segments}
    listings = {x.listing_id: x for x in model.listings}
    owners = {x.owner_id: x for x in model.supplier_policies}
    reliability_policies = {x.asset_id: x for x in model.asset_reliability_policies}
    asset_failure_rate_multiplier = {
        asset_id: 1.0 for listing in model.listings for asset_id in _listing_asset_ids(listing)
    }
    preventive_maintenance_map = {x.task_id: x for x in model.scheduled_preventive_maintenance}
    queue = _build_arrivals(model, replication)
    heapq.heapify(queue)
    sequence = max((x.sequence for x in queue), default=-1) + 1
    for maintenance in sorted(model.scheduled_preventive_maintenance, key=lambda row: (row.start_time_hours, row.task_id)):
        heapq.heappush(queue, _Event(
            float(maintenance.start_time_hours), 1, sequence,
            "preventive_maintenance_start", payload={"task_id": maintenance.task_id},
        ))
        sequence += 1
    for transfer in sorted(model.scheduled_asset_transfers, key=lambda row: (row.departure_time_hours, row.transfer_id)):
        if transfer.asset_lock_time_hours is not None:
            heapq.heappush(queue, _Event(
                float(transfer.asset_lock_time_hours), 1, sequence,
                "asset_transfer_lock", payload={"transfer_id": transfer.transfer_id},
            ))
            sequence += 1
        heapq.heappush(queue, _Event(
            float(transfer.departure_time_hours), 2, sequence,
            "asset_transfer_departure", payload={"transfer_id": transfer.transfer_id},
        ))
        sequence += 1
    requests: dict[str, _Request] = {}
    listing_asset_ids = {listing.listing_id: _listing_asset_ids(listing) for listing in model.listings}
    listing_asset_id_source = {
        listing.listing_id: ("provided" if listing.physical_asset_ids else "synthetic_listing_scoped")
        for listing in model.listings
    }
    asset_listing_ids: dict[str, set[str]] = {}
    asset_owner: dict[str, str | None] = {}
    asset_segment: dict[str, str] = {}
    asset_id_source: dict[str, str] = {}
    asset_service_zones: dict[str, set[str | None]] = {}
    for listing in model.listings:
        for asset_id in listing_asset_ids[listing.listing_id]:
            asset_listing_ids.setdefault(asset_id, set()).add(listing.listing_id)
            asset_owner[asset_id] = listing.owner_id
            asset_segment[asset_id] = listing.segment_id
            asset_id_source[asset_id] = listing_asset_id_source[listing.listing_id]
            asset_service_zones.setdefault(asset_id, set()).add(
                segments[listing.segment_id].service_zone_id
            )
    asset_free_at = {asset_id: 0.0 for asset_id in asset_listing_ids}
    explicit_initial_locations = {row.asset_id: row.zone_id for row in model.asset_initial_locations}
    asset_zone: dict[str, str | None] = {}
    for asset_id in asset_listing_ids:
        zones = asset_service_zones[asset_id]
        if asset_id in explicit_initial_locations:
            asset_zone[asset_id] = explicit_initial_locations[asset_id]
        elif len(zones) == 1:
            asset_zone[asset_id] = next(iter(zones))
        else:
            asset_zone[asset_id] = None
    asset_initial_zone = dict(asset_zone)
    transfer_lane_map = {lane.lane_id: lane for lane in model.transfer_lanes}
    scheduled_transfer_map = {row.transfer_id: row for row in model.scheduled_asset_transfers}
    asset_in_transit: set[str] = set()
    asset_transfer_reserved: set[str] = set()
    failed_asset_transfer_ids: set[str] = set()
    asset_transfer_counts = {asset_id: 0 for asset_id in asset_listing_ids}
    asset_transfer_costs = {asset_id: 0.0 for asset_id in asset_listing_ids}
    owner_assets: dict[str, set[str]] = {owner_id: set() for owner_id in owners}
    for asset_id, owner_id in asset_owner.items():
        if owner_id is not None:
            owner_assets[owner_id].add(asset_id)
    owner_slot_capacity = {
        owner_id: (
            int(owners[owner_id].shared_capacity_units)
            if owners[owner_id].shared_capacity_units is not None
            else len(asset_ids)
        )
        for owner_id, asset_ids in owner_assets.items()
    }
    owner_slot_free_at = {
        owner_id: [0.0] * capacity
        for owner_id, capacity in owner_slot_capacity.items()
    }
    event_log: list[dict[str, Any]] = []

    counts = {
        "requests_generated": sum(1 for item in queue if item.event_type == "request_arrival"), "requests_with_listing_selected": 0,
        "customer_no_purchase": 0, "offers_sent": 0, "owner_responses": 0,
        "owner_acceptances": 0, "owner_rejections": 0, "owner_no_responses": 0,
        "offers_withdrawn_before_response": 0,
        "owner_fulfilment_failures": 0, "third_party_capacity_failures": 0,
        "owned_stockouts": 0, "third_party_asset_pool_failures": 0,
        "third_party_owner_shared_capacity_failures": 0,
        "customer_cancellations_before_delivery": 0,
        "customer_cancellations_after_acceptance": 0, "deliveries_completed": 0,
        "selected_requests_pending_at_horizon": 0, "accepted_suppliers_pending_delivery_at_horizon": 0,
        "rentals_returned": 0, "active_rentals_at_horizon": 0,
        "rental_duration_tail_unresolved": 0,
        "asset_failure_events": 0, "owned_asset_failure_events": 0,
        "third_party_asset_failure_events": 0,
        "asset_repairs_completed": 0, "asset_repairs_ongoing_at_horizon": 0,
        "late_deliveries": 0, "extensions": 0,
        "asset_transfers_started": 0, "asset_transfers_completed": 0,
        "asset_transfer_failures": 0, "asset_transfers_in_transit_at_horizon": 0,
        "geographic_capacity_failures": 0,
        "preventive_maintenance_scheduled": len(model.scheduled_preventive_maintenance),
        "preventive_maintenance_started": 0,
        "preventive_maintenance_completed": 0,
        "preventive_maintenance_missed": 0,
        "preventive_maintenance_cost_toman": 0.0,
        "platform_borne_preventive_maintenance_cost_toman": 0.0,
        "owner_borne_preventive_maintenance_cost_toman": 0.0,
        "preventive_maintenance_downtime_hours": 0.0,
    }
    response_latencies: list[float] = []
    contribution = 0.0
    owner_transfer_cost = 0.0
    contribution_by_listing = {listing.listing_id: 0.0 for listing in model.listings}
    deliveries_by_listing = {listing.listing_id: 0 for listing in model.listings}
    rental_hours_by_listing = {listing.listing_id: 0.0 for listing in model.listings}
    maintenance_hours_by_listing = {listing.listing_id: 0.0 for listing in model.listings}
    deliveries_by_asset = {asset_id: 0 for asset_id in asset_listing_ids}
    rental_hours_by_asset = {asset_id: 0.0 for asset_id in asset_listing_ids}
    maintenance_hours_by_asset = {asset_id: 0.0 for asset_id in asset_listing_ids}
    failure_events_by_asset = {asset_id: 0 for asset_id in asset_listing_ids}
    repair_completed_by_asset = {asset_id: 0 for asset_id in asset_listing_ids}
    repair_ongoing_by_asset = {asset_id: 0 for asset_id in asset_listing_ids}
    repair_downtime_by_asset = {asset_id: 0.0 for asset_id in asset_listing_ids}
    repair_interruption_by_asset = {asset_id: 0.0 for asset_id in asset_listing_ids}
    repair_cost_by_asset = {asset_id: 0.0 for asset_id in asset_listing_ids}
    preventive_maintenance_downtime_by_asset = {asset_id: 0.0 for asset_id in asset_listing_ids}
    preventive_maintenance_cost_by_asset = {asset_id: 0.0 for asset_id in asset_listing_ids}
    preventive_maintenance_missed_by_asset = {asset_id: 0 for asset_id in asset_listing_ids}
    preventive_maintenance_started_by_asset = {asset_id: 0 for asset_id in asset_listing_ids}
    preventive_maintenance_completed_by_asset = {asset_id: 0 for asset_id in asset_listing_ids}
    owner_capacity_occupied_hours = {owner_id: 0.0 for owner_id in owner_slot_capacity}
    asset_repair_cost_total = 0.0
    platform_borne_asset_repair_cost = 0.0
    owner_borne_asset_repair_cost = 0.0
    platform_borne_asset_repair_cost_pv = 0.0
    owner_borne_asset_repair_cost_pv = 0.0
    asset_repair_downtime_hours_total = 0.0
    rental_service_interruption_hours_total = 0.0
    arrival_counts_by_hour = [0] * 24
    arrival_counts_by_weekday = [0] * 7

    def push(time_hours: float, priority: int, event_type: str, request: _Request,
             payload: dict[str, Any] | None = None) -> None:
        nonlocal sequence
        if time_hours < -1e-9:
            raise ValueError("event time cannot be negative")
        heapq.heappush(queue, _Event(
            max(0.0, time_hours), priority, sequence, event_type,
            request.request_id, request.segment_id, request.listing_id, payload or {},
        ))
        sequence += 1

    def log(time_hours: float, event_type: str, request: _Request, detail: str = "") -> None:
        if capture_event_log:
            event_log.append({
                "time_hours": round(float(time_hours), 6),
                "event_type": event_type,
                "request_id": request.request_id,
                "listing_id": request.listing_id,
                "owner_id": request.owner_id,
                "asset_id": request.asset_id,
                "owner_capacity_slot": request.owner_capacity_slot,
                "status": request.status,
                "detail": detail,
            })

    def schedule_next_asset_failure(request: _Request, from_time_hours: float) -> None:
        """Schedule the next failure during operating rental hours, if any.

        Independent stream keys keep failure draws reproducible and prevent
        reliability policies from changing arrivals, customer choice or the
        existing delivery/duration random streams. Repair time is excluded
        from operating exposure.
        """
        if request.asset_id is None or request.operating_end_time is None:
            return
        policy = reliability_policies.get(request.asset_id)
        if policy is None or float(policy.failure_rate_per_1000_operating_hours) <= 0:
            return
        available_operating_hours = min(request.operating_end_time, horizon) - from_time_hours
        if available_operating_hours <= 1e-9:
            return
        failure_index = request.failure_count + 1
        rng = np.random.default_rng(_child_seed(
            model.seed, replication,
            f"asset-failure:{request.asset_id}:{request.request_id}:{failure_index}",
        ))
        u = min(max(float(rng.random()), np.finfo(float).tiny), 1.0 - np.finfo(float).eps)
        rate_per_hour = (
            float(policy.failure_rate_per_1000_operating_hours)
            * float(asset_failure_rate_multiplier.get(request.asset_id, 1.0)) / 1000.0
        )
        time_to_failure = -math.log1p(-u) / rate_per_hour
        if time_to_failure < available_operating_hours - 1e-9:
            push(
                from_time_hours + time_to_failure, -1, "asset_failure", request,
                {"failure_index": failure_index},
            )

    def schedule_repair_completion(request: _Request, failure_time: float, failure_index: int) -> None:
        nonlocal asset_repair_cost_total, platform_borne_asset_repair_cost
        nonlocal owner_borne_asset_repair_cost, platform_borne_asset_repair_cost_pv
        nonlocal owner_borne_asset_repair_cost_pv, asset_repair_downtime_hours_total
        nonlocal rental_service_interruption_hours_total
        asset_id = request.asset_id
        if asset_id is None:
            raise RuntimeError("asset failure event is missing its physical asset_id")
        policy = reliability_policies[asset_id]
        rng = np.random.default_rng(_child_seed(
            model.seed, replication,
            f"asset-repair:{asset_id}:{request.request_id}:{failure_index}",
        ))
        response_delay = _triangular_from_u(
            float(rng.random()),
            float(policy.repair_response_delay_min_hours),
            float(policy.repair_response_delay_mode_hours),
            float(policy.repair_response_delay_max_hours),
        )
        repair_duration = _triangular_from_u(
            float(rng.random()),
            float(policy.repair_duration_min_hours),
            float(policy.repair_duration_mode_hours),
            float(policy.repair_duration_max_hours),
        )
        repair_complete_at = (
            failure_time + response_delay + repair_duration
            + float(policy.post_repair_check_hours)
        )
        request.repair_in_progress = True
        observed_repair_downtime = max(0.0, min(repair_complete_at, horizon) - failure_time)
        rental_end = request.operating_end_time if request.operating_end_time is not None else horizon
        interruption = max(0.0, min(repair_complete_at, rental_end, horizon) - failure_time)
        request.repair_interruption_hours += interruption
        repair_cost = float(policy.repair_cost_per_failure_toman)
        request.repair_cost_toman += repair_cost
        failure_events_by_asset[asset_id] += 1
        repair_downtime_by_asset[asset_id] += observed_repair_downtime
        repair_interruption_by_asset[asset_id] += interruption
        repair_cost_by_asset[asset_id] += repair_cost
        asset_repair_downtime_hours_total += observed_repair_downtime
        rental_service_interruption_hours_total += interruption
        asset_repair_cost_total += repair_cost

        discount_factor = 1.0 / (
            (1.0 + float(model.annual_discount_rate))
            ** (failure_time / 24.0 / 365.0)
        )
        discounted_repair_cost = repair_cost * discount_factor
        if policy.cost_bearer == "platform":
            platform_borne_asset_repair_cost += repair_cost
            platform_borne_asset_repair_cost_pv += discounted_repair_cost
        else:
            owner_borne_asset_repair_cost += repair_cost
            owner_borne_asset_repair_cost_pv += discounted_repair_cost

        # If repair finishes after customer return, keep the physical asset
        # and its owner-capacity slot blocked until repair plus post-return
        # cleaning/maintenance have both finished.
        if repair_complete_at > rental_end + 1e-9:
            release_at = repair_complete_at + request.post_return_service_hours
            previous_asset_release = asset_free_at[asset_id]
            asset_free_at[asset_id] = max(asset_free_at[asset_id], release_at)
            if request.owner_id is not None and request.owner_capacity_slot is not None:
                previous_owner_release = owner_slot_free_at[request.owner_id][request.owner_capacity_slot]
                owner_slot_free_at[request.owner_id][request.owner_capacity_slot] = max(
                    previous_owner_release, release_at
                )
                owner_capacity_occupied_hours[request.owner_id] += max(
                    0.0,
                    min(release_at, horizon) - min(previous_owner_release, horizon),
                )

        push(
            repair_complete_at, -2, "asset_repair_complete", request,
            {"failure_index": failure_index, "repair_duration_hours": repair_duration,
             "response_delay_hours": response_delay},
        )
        log(
            failure_time, "asset_failure", request,
            f"failure_index={failure_index};response_delay_hours={response_delay:.4f};"
            f"repair_duration_hours={repair_duration:.4f};repair_complete_at={repair_complete_at:.4f};"
            f"cost_bearer={policy.cost_bearer};repair_cost_toman={repair_cost:.2f}",
        )

    while queue:
        event = heapq.heappop(queue)
        if event.time_hours > horizon + 1e-9:
            break
        if event.event_type == "request_arrival":
            segment = segments[event.segment_id]
            hour_of_day = int(event.time_hours) % 24
            day_index = int(event.time_hours // 24)
            weekday_index = (int(segment.start_weekday_index) + day_index) % 7
            arrival_counts_by_hour[hour_of_day] += 1
            arrival_counts_by_weekday[weekday_index] += 1
            listing_ids = [x.listing_id for x in segment.listing_choices]
            weights = [float(x.probability) for x in segment.listing_choices]
            mark_rng = np.random.default_rng(_child_seed(model.seed, replication, f"request:{event.request_id}"))
            marks: dict[str, float | int] = {
                "choice": float(mark_rng.random()),
                "cancel": float(mark_rng.random()),
                "cancel_fraction": float(mark_rng.random()),
                "response": float(mark_rng.random()),
                "response_latency_u": float(mark_rng.random()),
                "accept": float(mark_rng.random()),
                "fulfil": float(mark_rng.random()),
                "owner_delivery_u": float(mark_rng.random()),
                "owned_delivery_u": float(mark_rng.random()),
                "duration_z": float(mark_rng.normal()),
                "duration_u": float(mark_rng.random()),
                "extension": float(mark_rng.random()),
                "extension_days_u": int(mark_rng.integers(
                    segment.extension_days_min, segment.extension_days_max + 1
                )),
                "maintenance": float(mark_rng.random()),
                "maintenance_u": float(mark_rng.random()),
            }
            choice_draw = float(marks["choice"])
            if choice_draw < float(segment.no_purchase_probability):
                counts["customer_no_purchase"] += 1
                if capture_event_log:
                    event_log.append({
                        "time_hours": round(float(event.time_hours), 6),
                        "event_type": "no_purchase",
                        "request_id": event.request_id,
                        "listing_id": None,
                        "owner_id": None,
                        "status": "no_purchase",
                        "detail": "outside option selected",
                    })
                continue
            remaining = choice_draw - float(segment.no_purchase_probability)
            chosen: str | None = None
            cumulative = 0.0
            total_weight = sum(weights)
            if total_weight <= 0:
                counts["customer_no_purchase"] += 1
                continue
            for listing_id, weight in zip(listing_ids, weights):
                cumulative += weight / total_weight
                if remaining / max(1e-12, 1.0 - float(segment.no_purchase_probability)) <= cumulative + 1e-12:
                    chosen = listing_id
                    break
            if chosen is None:
                chosen = listing_ids[-1]
            listing = listings[chosen]
            request = _Request(
                request_id=event.request_id,
                segment_id=segment.segment_id,
                arrival_time=event.time_hours,
                requested_start=event.time_hours + float(segment.booking_lead_time_hours),
                status="pending",
                listing_id=chosen,
                owner_id=listing.owner_id,
                marks=marks,
            )
            requests[request.request_id] = request
            counts["requests_with_listing_selected"] += 1
            log(event.time_hours, "listing_selected", request)

            if float(marks["cancel"]) < float(segment.customer_cancel_probability):
                cancel_at = event.time_hours + float(segment.booking_lead_time_hours) * float(marks["cancel_fraction"])
                push(cancel_at, 1, "customer_cancel", request)

            if listing.channel == "owned_listing":
                delay = _triangular_from_u(
                    float(marks["owned_delivery_u"]),
                    float(listing.delivery_delay_min_hours),
                    float(listing.delivery_delay_mode_hours),
                    float(listing.delivery_delay_max_hours),
                )
                push(request.requested_start + delay, 5, "delivery_attempt", request)
            else:
                counts["offers_sent"] += 1
                log(event.time_hours, "supplier_offer_sent", request)
                owner = owners[listing.owner_id]
                response_window = request.requested_start - float(segment.supplier_response_cutoff_hours) - event.time_hours
                if float(marks["response"]) >= float(owner.response_probability):
                    push(request.requested_start - float(segment.supplier_response_cutoff_hours), 2,
                         "owner_no_response", request)
                else:
                    latency = _triangular_from_u(
                        float(marks["response_latency_u"]),
                        float(owner.response_latency_min_hours),
                        float(owner.response_latency_mode_hours),
                        float(owner.response_latency_max_hours),
                    )
                    if latency > response_window:
                        push(request.requested_start - float(segment.supplier_response_cutoff_hours), 2,
                             "owner_no_response", request)
                    else:
                        push(event.time_hours + latency, 3, "owner_response", request,
                             {"response_latency_hours": latency})
            continue

        if event.event_type == "preventive_maintenance_start":
            maintenance = preventive_maintenance_map[event.payload["task_id"]]
            asset_id = maintenance.asset_id
            start_time = float(maintenance.start_time_hours)
            end_time = float(maintenance.end_time_hours)
            if (
                asset_free_at[asset_id] > event.time_hours + 1e-9
                or asset_id in asset_in_transit
                or asset_id in asset_transfer_reserved
            ):
                counts["preventive_maintenance_missed"] += 1
                preventive_maintenance_missed_by_asset[asset_id] += 1
                if capture_event_log:
                    event_log.append({
                        "time_hours": round(float(event.time_hours), 6),
                        "event_type": "preventive_maintenance_missed",
                        "request_id": None, "listing_id": None, "asset_id": asset_id,
                        "maintenance_task_id": maintenance.task_id,
                        "team_id": maintenance.team_id, "status": "missed",
                        "detail": "asset was occupied, reserved for transfer or in transit at the planned maintenance start",
                    })
                continue
            asset_free_at[asset_id] = max(asset_free_at[asset_id], end_time)
            counts["preventive_maintenance_started"] += 1
            preventive_maintenance_started_by_asset[asset_id] += 1
            downtime = max(0.0, end_time - start_time)
            cost = float(maintenance.direct_cost_toman)
            preventive_maintenance_downtime_by_asset[asset_id] += downtime
            preventive_maintenance_cost_by_asset[asset_id] += cost
            counts["preventive_maintenance_downtime_hours"] += downtime
            counts["preventive_maintenance_cost_toman"] += cost
            discount_factor = 1.0 / (
                (1.0 + float(model.annual_discount_rate))
                ** (start_time / 24.0 / 365.0)
            )
            if maintenance.cost_bearer == "platform":
                contribution -= cost * discount_factor
                counts["platform_borne_preventive_maintenance_cost_toman"] += cost
            else:
                counts["owner_borne_preventive_maintenance_cost_toman"] += cost
            if capture_event_log:
                event_log.append({
                    "time_hours": round(float(event.time_hours), 6),
                    "event_type": "preventive_maintenance_started",
                    "request_id": None, "listing_id": None, "asset_id": asset_id,
                    "maintenance_task_id": maintenance.task_id,
                    "team_id": maintenance.team_id, "status": "in_maintenance",
                    "detail": (f"action={maintenance.action_kind};end_time_hours={end_time:.4f};"
                               f"cost_toman={cost:.2f};cost_bearer={maintenance.cost_bearer}"),
                })
            heapq.heappush(queue, _Event(
                end_time, -3, sequence, "preventive_maintenance_complete",
                payload={"task_id": maintenance.task_id},
            ))
            sequence += 1
            continue

        if event.event_type == "preventive_maintenance_complete":
            maintenance = preventive_maintenance_map[event.payload["task_id"]]
            asset_failure_rate_multiplier[maintenance.asset_id] = float(
                maintenance.post_maintenance_failure_rate_multiplier
            )
            preventive_maintenance_completed_by_asset[maintenance.asset_id] += 1
            counts["preventive_maintenance_completed"] += 1
            if capture_event_log:
                event_log.append({
                    "time_hours": round(float(event.time_hours), 6),
                    "event_type": "preventive_maintenance_completed",
                    "request_id": None, "listing_id": None, "asset_id": maintenance.asset_id,
                    "maintenance_task_id": maintenance.task_id,
                    "team_id": maintenance.team_id, "status": "available",
                    "detail": "planned maintenance window completed; the physical asset is eligible for subsequent use",
                })
            continue

        if event.event_type == "asset_transfer_lock":
            transfer = scheduled_transfer_map[event.payload["transfer_id"]]
            lane = transfer_lane_map[transfer.lane_id]
            asset_id = transfer.asset_id
            if (
                asset_zone.get(asset_id) != lane.origin_zone_id
                or asset_free_at[asset_id] > event.time_hours + 1e-9
                or asset_id in asset_in_transit
                or asset_id in asset_transfer_reserved
            ):
                counts["asset_transfer_failures"] += 1
                failed_asset_transfer_ids.add(transfer.transfer_id)
                if capture_event_log:
                    event_log.append({
                        "time_hours": round(float(event.time_hours), 6),
                        "event_type": "asset_transfer_failed",
                        "request_id": None, "listing_id": None,
                        "asset_id": asset_id, "transfer_id": transfer.transfer_id,
                        "status": "failed",
                        "detail": "asset was not free at its origin when pickup/loading reservation began",
                    })
                continue
            asset_transfer_reserved.add(asset_id)
            if capture_event_log:
                event_log.append({
                    "time_hours": round(float(event.time_hours), 6),
                    "event_type": "asset_transfer_pickup_started",
                    "request_id": None, "listing_id": None,
                    "asset_id": asset_id, "transfer_id": transfer.transfer_id,
                    "from_zone_id": lane.origin_zone_id,
                    "to_zone_id": lane.destination_zone_id,
                    "status": "reserved_at_origin",
                    "detail": "asset is unavailable for new rentals while pickup/loading service is in progress",
                })
            continue

        if event.event_type == "asset_transfer_departure":
            transfer = scheduled_transfer_map[event.payload["transfer_id"]]
            lane = transfer_lane_map[transfer.lane_id]
            asset_id = transfer.asset_id
            if transfer.transfer_id in failed_asset_transfer_ids:
                continue
            requires_lock = transfer.asset_lock_time_hours is not None
            lock_ok = (asset_id in asset_transfer_reserved) if requires_lock else (asset_id not in asset_transfer_reserved)
            if (
                not lock_ok
                or asset_zone.get(asset_id) != lane.origin_zone_id
                or asset_free_at[asset_id] > event.time_hours + 1e-9
                or asset_id in asset_in_transit
            ):
                counts["asset_transfer_failures"] += 1
                asset_transfer_reserved.discard(asset_id)
                if capture_event_log:
                    event_log.append({
                        "time_hours": round(float(event.time_hours), 6),
                        "event_type": "asset_transfer_failed",
                        "request_id": None, "listing_id": None,
                        "asset_id": asset_id, "transfer_id": transfer.transfer_id,
                        "status": "failed",
                        "detail": "asset is not available at the lane origin at scheduled vehicle departure",
                    })
                continue
            asset_transfer_reserved.discard(asset_id)
            asset_zone[asset_id] = None
            asset_in_transit.add(asset_id)
            counts["asset_transfers_started"] += 1
            asset_transfer_counts[asset_id] += 1
            transfer_cost = float(lane.cost_per_asset_toman)
            asset_transfer_costs[asset_id] += transfer_cost
            if lane.cost_bearer == "platform":
                contribution -= transfer_cost
            else:
                owner_transfer_cost += transfer_cost
            counts["asset_transfer_cost_toman"] = counts.get("asset_transfer_cost_toman", 0.0) + transfer_cost
            if lane.cost_bearer == "platform":
                counts["platform_borne_transfer_cost_toman"] = counts.get("platform_borne_transfer_cost_toman", 0.0) + transfer_cost
            if capture_event_log:
                event_log.append({
                    "time_hours": round(float(event.time_hours), 6),
                    "event_type": "asset_transfer_departed",
                    "request_id": None, "listing_id": None,
                    "asset_id": asset_id, "transfer_id": transfer.transfer_id,
                    "from_zone_id": lane.origin_zone_id,
                    "to_zone_id": lane.destination_zone_id,
                    "status": "in_transit",
                    "detail": f"travel_time_hours={float(lane.travel_time_hours):.4f}",
                })
            arrival_time = (
                float(transfer.planned_arrival_time_hours)
                if transfer.planned_arrival_time_hours is not None
                else event.time_hours + float(lane.travel_time_hours)
            )
            heapq.heappush(queue, _Event(
                arrival_time, 0, sequence,
                "asset_transfer_arrival",
                payload={"transfer_id": transfer.transfer_id},
            ))
            sequence += 1
            continue
        if event.event_type == "asset_transfer_arrival":
            transfer = scheduled_transfer_map[event.payload["transfer_id"]]
            lane = transfer_lane_map[transfer.lane_id]
            asset_id = transfer.asset_id
            if asset_id in asset_in_transit:
                asset_zone[asset_id] = lane.destination_zone_id
                asset_in_transit.remove(asset_id)
                counts["asset_transfers_completed"] += 1
                if capture_event_log:
                    event_log.append({
                        "time_hours": round(float(event.time_hours), 6),
                        "event_type": "asset_transfer_arrived",
                        "request_id": None, "listing_id": None,
                        "asset_id": asset_id, "transfer_id": transfer.transfer_id,
                        "from_zone_id": lane.origin_zone_id,
                        "to_zone_id": lane.destination_zone_id,
                        "status": "arrived", "detail": "asset available at destination zone",
                    })
            continue
        request = requests.get(event.request_id or "")
        if request is None:
            continue
        listing = listings[request.listing_id]
        segment = segments[request.segment_id]
        if event.event_type == "asset_failure":
            if request.status != "delivered" or request.repair_in_progress:
                continue
            failure_index = int(event.payload["failure_index"])
            if failure_index != request.failure_count + 1:
                raise RuntimeError("asset failure event sequence is inconsistent")
            request.failure_count += 1
            counts["asset_failure_events"] += 1
            if listing.channel == "owned_listing":
                counts["owned_asset_failure_events"] += 1
            else:
                counts["third_party_asset_failure_events"] += 1
            schedule_repair_completion(request, event.time_hours, failure_index)
        elif event.event_type == "asset_repair_complete":
            if not request.repair_in_progress:
                continue
            request.repair_in_progress = False
            asset_id = request.asset_id
            if asset_id is None:
                raise RuntimeError("asset repair completion is missing asset_id")
            counts["asset_repairs_completed"] += 1
            repair_completed_by_asset[asset_id] += 1
            log(
                event.time_hours, "asset_repair_complete", request,
                f"failure_index={event.payload['failure_index']};"
                f"repair_duration_hours={event.payload['repair_duration_hours']:.4f};"
                f"response_delay_hours={event.payload['response_delay_hours']:.4f}",
            )
            if request.status == "delivered":
                schedule_next_asset_failure(request, event.time_hours)
        elif event.event_type == "customer_cancel":
            if request.status in {"pending", "owner_accepted"}:
                if request.status == "owner_accepted":
                    counts["customer_cancellations_after_acceptance"] += 1
                else:
                    counts["customer_cancellations_before_delivery"] += 1
                    if listing.channel == "third_party_listing":
                        counts["offers_withdrawn_before_response"] += 1
                request.status = "customer_cancelled"
                log(event.time_hours, "customer_cancel", request)
        elif event.event_type == "owner_no_response":
            if request.status == "pending":
                request.status = "owner_no_response"
                counts["owner_no_responses"] += 1
                log(event.time_hours, "owner_no_response", request)
        elif event.event_type == "owner_response":
            if request.status == "pending":
                counts["owner_responses"] += 1
                response_latencies.append(float(event.payload["response_latency_hours"]))
                owner = owners[request.owner_id]
                if float(request.marks["accept"]) < float(owner.acceptance_probability_given_response):
                    request.status = "owner_accepted"
                    request.accepted_time = event.time_hours
                    counts["owner_acceptances"] += 1
                    log(event.time_hours, "owner_accepted", request)
                    delay = _triangular_from_u(
                        float(request.marks["owner_delivery_u"]),
                        float(owner.delivery_delay_min_hours),
                        float(owner.delivery_delay_mode_hours),
                        float(owner.delivery_delay_max_hours),
                    )
                    delivery_time = request.requested_start + delay
                    if float(request.marks["fulfil"]) < float(owner.fulfilment_probability_given_acceptance):
                        push(delivery_time, 5, "delivery_attempt", request)
                    else:
                        push(delivery_time, 4, "owner_fulfilment_failure", request)
                else:
                    request.status = "owner_rejected"
                    counts["owner_rejections"] += 1
                    log(event.time_hours, "owner_rejected", request)
        elif event.event_type == "owner_fulfilment_failure":
            if request.status == "owner_accepted":
                request.status = "owner_fulfilment_failure"
                counts["owner_fulfilment_failures"] += 1
                log(event.time_hours, "owner_fulfilment_failure", request)
        elif event.event_type == "delivery_attempt":
            if request.status not in {"pending", "owner_accepted"}:
                continue
            target_zone = segment.service_zone_id
            zone_assets = [
                asset_id for asset_id in listing_asset_ids[listing.listing_id]
                if target_zone is None or asset_zone.get(asset_id) == target_zone
            ]
            available_assets = [
                asset_id for asset_id in zone_assets
                if asset_free_at[asset_id] <= event.time_hours + 1e-9
                and asset_id not in asset_in_transit
                and asset_id not in asset_transfer_reserved
            ]
            if not available_assets:
                if target_zone is not None and not zone_assets:
                    counts["geographic_capacity_failures"] = counts.get("geographic_capacity_failures", 0) + 1
                    if listing.channel == "owned_listing":
                        request.status = "owned_geographic_stockout"
                        counts["owned_stockouts"] += 1
                    else:
                        request.status = "third_party_geographic_capacity_failure"
                        counts["third_party_capacity_failures"] += 1
                    log(event.time_hours, "geographic_capacity_failure", request,
                        f"no physical asset for listing is located in zone {target_zone}")
                    continue
                if listing.channel == "owned_listing":
                    request.status = "owned_stockout"
                    counts["owned_stockouts"] += 1
                    log(event.time_hours, "owned_stockout", request)
                else:
                    request.status = "owner_asset_capacity_failure"
                    counts["third_party_capacity_failures"] += 1
                    counts["third_party_asset_pool_failures"] += 1
                    log(event.time_hours, "owner_asset_capacity_failure", request)
                continue
            asset_id = min(available_assets, key=lambda key: (asset_free_at[key], key))
            owner_slot: int | None = None
            if listing.channel == "third_party_listing":
                owner_slots = owner_slot_free_at[str(listing.owner_id)]
                available_slots = [
                    idx for idx, available_at in enumerate(owner_slots)
                    if available_at <= event.time_hours + 1e-9
                ]
                if not available_slots:
                    request.status = "owner_shared_capacity_failure"
                    counts["third_party_capacity_failures"] += 1
                    counts["third_party_owner_shared_capacity_failures"] += 1
                    log(event.time_hours, "owner_shared_capacity_failure", request)
                    continue
                owner_slot = min(available_slots, key=lambda idx: (owner_slots[idx], idx))
            request.asset_id = asset_id
            request.unit_index = listing_asset_ids[listing.listing_id].index(asset_id)
            request.owner_capacity_slot = owner_slot
            request.status = "delivered"
            request.delivered_time = event.time_hours
            counts["deliveries_completed"] += 1
            deliveries_by_listing[listing.listing_id] += 1
            delay = max(0.0, event.time_hours - request.requested_start)
            if delay > float(segment.customer_service_tolerance_hours):
                counts["late_deliveries"] += 1
            duration_tail_unresolved = False
            if listing.rental_duration_km_curve:
                duration_days, duration_tail_unresolved = _sample_kaplan_meier_duration(
                    listing.rental_duration_km_curve, float(request.marks["duration_u"])
                )
            else:
                mean = float(segment.rental_duration_mean_days)
                cv = float(segment.rental_duration_cv)
                if cv <= 1e-12:
                    duration_days = mean
                else:
                    sigma = math.sqrt(math.log1p(cv * cv))
                    mu = math.log(mean) - 0.5 * sigma * sigma
                    duration_days = math.exp(mu + sigma * float(request.marks["duration_z"]))
            if duration_tail_unresolved:
                # The KM curve does not identify a return time beyond its observed
                # support. Hold the resource through the remainder of this run.
                counts["rental_duration_tail_unresolved"] += 1
                actual_return = None
                resource_release = float("inf")
                cleaning_hours = 0.0
                maintenance_hours = 0.0
                observed_rental_hours = max(0.0, horizon - event.time_hours)
                observed_downtime_hours = 0.0
                duration_label = f"duration_tail_censored_at={duration_days:.4f}d"
            else:
                # Kaplan-Meier durations already include observed extensions;
                # extension sampling is allowed only on the parametric fallback.
                if float(request.marks["extension"]) < float(segment.extension_probability):
                    extension_days = int(request.marks["extension_days_u"])
                    duration_days += extension_days
                    counts["extensions"] += 1
                else:
                    extension_days = 0
                duration_hours = duration_days * 24.0
                cleaning_hours = float(listing.cleaning_hours)
                maintenance_hours = 0.0
                if float(request.marks["maintenance"]) < float(listing.maintenance_probability):
                    lo = float(listing.maintenance_downtime_min_hours)
                    hi = float(listing.maintenance_downtime_max_hours)
                    maintenance_hours = lo + float(request.marks["maintenance_u"]) * (hi - lo)
                actual_return = event.time_hours + duration_hours
                resource_release = actual_return + cleaning_hours + maintenance_hours
                observed_rental_hours = max(0.0, min(actual_return, horizon) - event.time_hours)
                observed_downtime_hours = min(
                    cleaning_hours + maintenance_hours,
                    max(0.0, horizon - actual_return),
                )
                duration_label = f"duration_days={duration_days:.4f};extension_days={extension_days}"
            asset_free_at[asset_id] = resource_release
            if request.owner_id is not None and owner_slot is not None:
                owner_slot_free_at[request.owner_id][owner_slot] = resource_release
                owner_capacity_occupied_hours[request.owner_id] += max(
                    0.0, min(resource_release, horizon) - event.time_hours
                )
            request.return_time = actual_return
            request.operating_end_time = actual_return if actual_return is not None else horizon
            request.post_return_service_hours = cleaning_hours + maintenance_hours
            rental_hours_by_listing[listing.listing_id] += observed_rental_hours
            maintenance_hours_by_listing[listing.listing_id] += observed_downtime_hours
            deliveries_by_asset[asset_id] += 1
            rental_hours_by_asset[asset_id] += observed_rental_hours
            maintenance_hours_by_asset[asset_id] += observed_downtime_hours
            request.planned_duration_days = None if duration_tail_unresolved else duration_days
            margin = _unit_contribution(listing, float(model.payment_processor_fee_rate))
            discount_factor = 1.0 / ((1.0 + float(model.annual_discount_rate)) ** (event.time_hours / 24.0 / 365.0))
            contribution += margin * discount_factor
            contribution_by_listing[listing.listing_id] += margin * discount_factor
            log(event.time_hours, "rental_delivered", request,
                f"{duration_label};unit_index={request.unit_index};asset_id={asset_id};"
                f"owner_slot={owner_slot};duration_tail_unresolved={duration_tail_unresolved}")
            schedule_next_asset_failure(request, event.time_hours)
            if actual_return is not None:
                push(actual_return, 0, "rental_return", request)
        elif event.event_type == "rental_return":
            if request.status == "delivered":
                request.status = "returned"
                counts["rentals_returned"] += 1
                log(event.time_hours, "rental_return", request)

    counts["active_rentals_at_horizon"] = sum(1 for x in requests.values() if x.status == "delivered")
    ongoing_repairs = [x for x in requests.values() if x.repair_in_progress]
    counts["asset_repairs_ongoing_at_horizon"] = len(ongoing_repairs)
    for request in ongoing_repairs:
        if request.asset_id is not None:
            repair_ongoing_by_asset[request.asset_id] += 1
    counts["asset_transfers_in_transit_at_horizon"] = len(asset_in_transit)
    counts["selected_requests_pending_at_horizon"] = sum(
        1 for x in requests.values() if x.status == "pending"
    )
    counts["accepted_suppliers_pending_delivery_at_horizon"] = sum(
        1 for x in requests.values() if x.status == "owner_accepted"
    )
    observed_rental_durations = [
        max(0.0, min(float(x.return_time or horizon), horizon) - float(x.delivered_time)) / 24.0
        for x in requests.values() if x.delivered_time is not None
    ]
    resolved_offers = max(0, counts["offers_sent"] - counts["offers_withdrawn_before_response"]
                         - sum(1 for x in requests.values()
                               if x.status == "pending" and x.listing_id is not None
                               and listings[x.listing_id].channel == "third_party_listing"))
    resolved_acceptances = max(0, counts["owner_acceptances"]
                              - counts["customer_cancellations_after_acceptance"]
                              - counts["accepted_suppliers_pending_delivery_at_horizon"])
    total_capacity_hours = len(asset_free_at) * horizon
    total_rental_hours = sum(rental_hours_by_asset.values())
    owner_capacity_hours = sum(owner_slot_capacity.values()) * horizon
    owner_capacity_busy_hours = sum(owner_capacity_occupied_hours.values())
    selected = counts["requests_with_listing_selected"]
    metrics: dict[str, float] = {
        **{key: float(value) for key, value in counts.items()},
        "owner_response_rate": (counts["owner_responses"] / resolved_offers if resolved_offers else 0.0),
        "owner_no_response_rate": (counts["owner_no_responses"] / resolved_offers if resolved_offers else 0.0),
        "owner_rejection_rate_given_response": (counts["owner_rejections"] / counts["owner_responses"] if counts["owner_responses"] else 0.0),
        "owner_offer_resolution_rate": (resolved_offers / counts["offers_sent"] if counts["offers_sent"] else 0.0),
        "owner_fulfilment_failure_rate_given_resolved_acceptance": (counts["owner_fulfilment_failures"] / resolved_acceptances if resolved_acceptances else 0.0),
        "owner_acceptance_rate_given_response": (counts["owner_acceptances"] / counts["owner_responses"] if counts["owner_responses"] else 0.0),
        "fulfilment_rate_selected_requests": (counts["deliveries_completed"] / selected if selected else 0.0),
        "fulfilment_rate_all_arrivals": (counts["deliveries_completed"] / counts["requests_generated"] if counts["requests_generated"] else 0.0),
        "customer_cancellation_rate_selected_requests": ((counts["customer_cancellations_before_delivery"] + counts["customer_cancellations_after_acceptance"]) / selected if selected else 0.0),
        "mean_owner_response_hours": (float(np.mean(response_latencies)) if response_latencies else 0.0),
        "mean_observed_rental_duration_days": (float(np.mean(observed_rental_durations)) if observed_rental_durations else 0.0),
        "platform_contribution_toman": float(contribution),
        "platform_borne_asset_repair_cost_toman": float(platform_borne_asset_repair_cost),
        "platform_borne_asset_repair_cost_pv_toman": float(platform_borne_asset_repair_cost_pv),
        "owner_borne_asset_repair_cost_toman": float(owner_borne_asset_repair_cost),
        "owner_borne_asset_repair_cost_pv_toman": float(owner_borne_asset_repair_cost_pv),
        "asset_repair_cost_toman": float(asset_repair_cost_total),
        "platform_contribution_after_platform_repair_cost_toman": float(
            contribution - platform_borne_asset_repair_cost_pv
        ),
        "asset_repair_downtime_hours": float(asset_repair_downtime_hours_total),
        "preventive_maintenance_downtime_hours": float(counts["preventive_maintenance_downtime_hours"]),
        "preventive_maintenance_cost_toman": float(counts["preventive_maintenance_cost_toman"]),
        "platform_borne_preventive_maintenance_cost_toman": float(counts["platform_borne_preventive_maintenance_cost_toman"]),
        "owner_borne_preventive_maintenance_cost_toman": float(counts["owner_borne_preventive_maintenance_cost_toman"]),
        "platform_contribution_after_all_asset_service_costs_toman": float(
            contribution - platform_borne_asset_repair_cost_pv
        ),
        "rental_service_interruption_hours": float(rental_service_interruption_hours_total),
        "assets_with_reliability_policy": float(len(reliability_policies)),
        "assets_without_reliability_policy": float(len(asset_listing_ids) - len(reliability_policies)),
        "rental_asset_utilization": (total_rental_hours / total_capacity_hours if total_capacity_hours else 0.0),
        "unique_physical_assets": float(len(asset_free_at)),
        "effective_failure_rate_multiplier_at_horizon": (
            float(np.mean(list(asset_failure_rate_multiplier.values()))) if asset_failure_rate_multiplier else 1.0
        ),
        "asset_transfer_cost_toman": float(counts.get("asset_transfer_cost_toman", 0.0)),
        "platform_borne_transfer_cost_toman": float(counts.get("platform_borne_transfer_cost_toman", 0.0)),
        "owner_borne_transfer_cost_toman": float(owner_transfer_cost),
        "owner_shared_capacity_units": float(sum(owner_slot_capacity.values())),
        "owner_shared_capacity_utilization": (
            owner_capacity_busy_hours / owner_capacity_hours if owner_capacity_hours else 0.0
        ),
        **{f"arrivals_hour_{hour:02d}": float(value)
           for hour, value in enumerate(arrival_counts_by_hour)},
        **{f"arrivals_weekday_{day}": float(value)
           for day, value in enumerate(arrival_counts_by_weekday)},
    }
    per_listing = []
    for item in sorted(model.listings, key=lambda x: x.listing_id):
        cap_hours = item.capacity_units * horizon
        per_listing.append({
            "listing_id": item.listing_id,
            "segment_id": item.segment_id,
            "service_zone_id": segments[item.segment_id].service_zone_id,
            "channel": item.channel,
            "owner_id": item.owner_id,
            "capacity_units": item.capacity_units,
            "physical_asset_ids": listing_asset_ids[item.listing_id],
            "physical_asset_id_source": listing_asset_id_source[item.listing_id],
            "shared_physical_asset_count": sum(
                1 for asset_id in listing_asset_ids[item.listing_id]
                if len(asset_listing_ids[asset_id]) > 1
            ),
            "deliveries": deliveries_by_listing[item.listing_id],
            "rental_occupancy_hours": round(rental_hours_by_listing[item.listing_id], 6),
            "post_return_downtime_hours": round(maintenance_hours_by_listing[item.listing_id], 6),
            "utilization": (rental_hours_by_listing[item.listing_id] / cap_hours if cap_hours else 0.0),
            "platform_contribution_toman": round(contribution_by_listing[item.listing_id], 6),
        })
    per_asset = []
    for asset_id in sorted(asset_listing_ids):
        capacity = horizon
        per_asset.append({
            "asset_id": asset_id,
            "channel": asset_identity_channel(model, asset_id),
            "owner_id": asset_owner[asset_id],
            "segment_id": asset_segment[asset_id],
            "service_zone_id": segments[asset_segment[asset_id]].service_zone_id,
            "initial_service_zone_id": asset_initial_zone.get(asset_id),
            "final_service_zone_id": asset_zone.get(asset_id),
            "in_transit_at_horizon": asset_id in asset_in_transit,
            "reserved_for_transfer_pickup_at_horizon": asset_id in asset_transfer_reserved,
            "transfers_started": asset_transfer_counts[asset_id],
            "transfer_cost_toman": round(asset_transfer_costs[asset_id], 6),
            "listing_ids": sorted(asset_listing_ids[asset_id]),
            "asset_id_source": asset_id_source[asset_id],
            "deliveries": deliveries_by_asset[asset_id],
            "rental_occupancy_hours": round(rental_hours_by_asset[asset_id], 6),
            "post_return_downtime_hours": round(maintenance_hours_by_asset[asset_id], 6),
            "reliability_policy_configured": asset_id in reliability_policies,
            "failure_events": failure_events_by_asset[asset_id],
            "repairs_completed": repair_completed_by_asset[asset_id],
            "repairs_ongoing_at_horizon": repair_ongoing_by_asset[asset_id],
            "repair_downtime_hours": round(repair_downtime_by_asset[asset_id], 6),
            "rental_service_interruption_hours": round(repair_interruption_by_asset[asset_id], 6),
            "failure_repair_cost_toman": round(repair_cost_by_asset[asset_id], 6),
            "preventive_maintenance_count_scheduled": sum(1 for row in model.scheduled_preventive_maintenance if row.asset_id == asset_id),
            "preventive_maintenance_count_started": preventive_maintenance_started_by_asset[asset_id],
            "preventive_maintenance_count_completed": preventive_maintenance_completed_by_asset[asset_id],
            "preventive_maintenance_missed": preventive_maintenance_missed_by_asset[asset_id],
            "preventive_maintenance_downtime_hours": round(preventive_maintenance_downtime_by_asset[asset_id], 6),
            "preventive_maintenance_cost_toman": round(preventive_maintenance_cost_by_asset[asset_id], 6),
            "effective_failure_rate_multiplier_at_horizon": round(asset_failure_rate_multiplier[asset_id], 8),
            "utilization": rental_hours_by_asset[asset_id] / capacity if capacity else 0.0,
        })
    return ReplicationResult(
        replication_index=replication,
        seed=_child_seed(model.seed, replication, "replication-report"),
        metrics=metrics,
        per_listing=per_listing,
        per_asset=per_asset,
        arrival_counts_by_hour=arrival_counts_by_hour,
        arrival_counts_by_weekday=arrival_counts_by_weekday,
        event_log=event_log if capture_event_log else None,
    )


def _sample_kaplan_meier_duration(curve, uniform_draw: float) -> tuple[float, bool]:
    """Inverse-sample observed return mass; flag residual survival as censored.

    The final KM survival probability is not converted into an invented tail.
    If the draw lands in that residual mass, the asset remains unavailable for
    the rest of the finite simulation horizon.
    """
    if not 0.0 <= uniform_draw < 1.0:
        raise ValueError("uniform_draw must be in [0, 1)")
    previous_survival = 1.0
    cumulative_event_mass = 0.0
    last_time = 0.0
    for point in curve:
        time = float(point.duration_days)
        survival = float(point.survival_probability)
        event_mass = max(0.0, previous_survival - survival)
        if uniform_draw < cumulative_event_mass + event_mass - 1e-15:
            return time, False
        cumulative_event_mass += event_mass
        previous_survival = survival
        last_time = time
    if last_time <= 0:
        raise ValueError("Kaplan-Meier curve must contain a positive observed support time")
    return last_time, True


def _triangular_from_u(u: float, low: float, mode: float, high: float) -> float:
    if abs(high - low) <= 1e-12:
        return low
    split = (mode - low) / (high - low)
    if u < split:
        return low + math.sqrt(u * (high - low) * (mode - low))
    return high - math.sqrt((1.0 - u) * (high - low) * (high - mode))


def _metric_summary(values: list[float] | np.ndarray) -> MetricSummary:
    array = np.asarray(values, dtype=float)
    return MetricSummary(
        mean=float(np.mean(array)),
        standard_deviation=float(np.std(array, ddof=1)) if len(array) > 1 else 0.0,
        p05=float(np.quantile(array, 0.05)),
        median=float(np.quantile(array, 0.50)),
        p95=float(np.quantile(array, 0.95)),
    )


def run_simulation(
    model: EventSimulationConfig,
    *,
    replications: int = 100,
    seed: int | None = None,
    capture_event_log: bool = False,
) -> SimulationRunReport:
    if replications < 1 or replications > 10_000:
        raise ValueError("replications must be between 1 and 10000")
    if capture_event_log and replications != 1:
        raise ValueError("event-log capture is restricted to exactly one replication to control output size")
    base_seed = int(model.seed if seed is None else seed)
    if base_seed < 0:
        raise ValueError("seed must be non-negative")
    effective_model = model.model_copy(update={"seed": base_seed})
    results = [
        _simulate_replication(effective_model, i, capture_event_log=capture_event_log)
        for i in range(replications)
    ]
    metric_names = sorted(results[0].metrics)
    aggregate = {}
    for name in metric_names:
        values = np.asarray([float(r.metrics[name]) for r in results], dtype=float)
        aggregate[name] = {
            "mean": float(np.mean(values)),
            "standard_deviation": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0,
            "p05": float(np.quantile(values, 0.05)),
            "median": float(np.quantile(values, 0.50)),
            "p95": float(np.quantile(values, 0.95)),
        }
    per_listing_aggregates: list[dict[str, Any]] = []
    for first_listing in results[0].per_listing:
        listing_id = first_listing["listing_id"]
        summary_row: dict[str, Any] = {
            "listing_id": listing_id,
            "segment_id": first_listing["segment_id"],
            "service_zone_id": first_listing["service_zone_id"],
            "channel": first_listing["channel"],
            "owner_id": first_listing["owner_id"],
            "capacity_units": first_listing["capacity_units"],
            "physical_asset_ids": first_listing["physical_asset_ids"],
            "physical_asset_id_source": first_listing["physical_asset_id_source"],
            "shared_physical_asset_count": first_listing["shared_physical_asset_count"],
        }
        for metric in ("deliveries", "rental_occupancy_hours", "post_return_downtime_hours",
                       "utilization", "platform_contribution_toman"):
            vals = np.asarray([
                float(next(row for row in rep.per_listing if row["listing_id"] == listing_id)[metric])
                for rep in results
            ], dtype=float)
            summary_row[f"{metric}_mean"] = float(np.mean(vals))
            summary_row[f"{metric}_standard_deviation"] = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
            summary_row[f"{metric}_p05"] = float(np.quantile(vals, 0.05))
            summary_row[f"{metric}_median"] = float(np.quantile(vals, 0.50))
            summary_row[f"{metric}_p95"] = float(np.quantile(vals, 0.95))
        per_listing_aggregates.append(summary_row)

    per_asset_aggregates: list[dict[str, Any]] = []
    for first_asset in results[0].per_asset:
        asset_id = first_asset["asset_id"]
        summary_row = {
            "asset_id": asset_id,
            "channel": first_asset["channel"],
            "owner_id": first_asset["owner_id"],
            "segment_id": first_asset["segment_id"],
            "service_zone_id": first_asset["service_zone_id"],
            "initial_service_zone_id": first_asset.get("initial_service_zone_id"),
            "final_service_zone_distribution": {},
            "in_transit_at_horizon_probability": 0.0,
            "listing_ids": first_asset["listing_ids"],
            "asset_id_source": first_asset["asset_id_source"],
            "reliability_policy_configured": first_asset["reliability_policy_configured"],
        }
        final_zone_counts: dict[str, int] = {}
        transit_count = 0
        for rep in results:
            record = next(row for row in rep.per_asset if row["asset_id"] == asset_id)
            final_zone = record.get("final_service_zone_id")
            final_zone_key = str(final_zone) if final_zone is not None else "in_transit_or_unlocated"
            final_zone_counts[final_zone_key] = final_zone_counts.get(final_zone_key, 0) + 1
            transit_count += int(bool(record.get("in_transit_at_horizon", False)))
        summary_row["final_service_zone_distribution"] = {
            key: value / len(results) for key, value in sorted(final_zone_counts.items())
        }
        summary_row["in_transit_at_horizon_probability"] = transit_count / len(results)
        for metric in ("deliveries", "rental_occupancy_hours",
                       "post_return_downtime_hours", "utilization",
                       "transfers_started", "transfer_cost_toman",
                       "failure_events", "repairs_completed", "repairs_ongoing_at_horizon",
                       "repair_downtime_hours", "rental_service_interruption_hours",
                       "failure_repair_cost_toman", "preventive_maintenance_count_scheduled",
                       "preventive_maintenance_count_completed", "preventive_maintenance_missed", "preventive_maintenance_downtime_hours",
                       "preventive_maintenance_cost_toman", "effective_failure_rate_multiplier_at_horizon"):
            vals = np.asarray([
                float(next(row for row in rep.per_asset if row["asset_id"] == asset_id)[metric])
                for rep in results
            ], dtype=float)
            summary_row[f"{metric}_mean"] = float(np.mean(vals))
            summary_row[f"{metric}_standard_deviation"] = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
            summary_row[f"{metric}_p05"] = float(np.quantile(vals, 0.05))
            summary_row[f"{metric}_median"] = float(np.quantile(vals, 0.50))
            summary_row[f"{metric}_p95"] = float(np.quantile(vals, 0.95))
        per_asset_aggregates.append(summary_row)

    # Normalize temporal histograms by the number of comparable calendar
    # periods in each replication: per simulated day for hour-of-day, and per
    # occurrence of each weekday for weekday profiles.
    start_weekday = int(effective_model.segments[0].start_weekday_index)
    weekday_occurrences = [
        sum(1 for day_index in range(effective_model.horizon_days)
            if (start_weekday + day_index) % 7 == weekday)
        for weekday in range(7)
    ]
    hourly_arrival_aggregates = [
        _metric_summary([
            float(rep.arrival_counts_by_hour[hour]) / effective_model.horizon_days
            for rep in results
        ])
        for hour in range(24)
    ]
    weekday_arrival_aggregates = [
        _metric_summary([
            float(rep.arrival_counts_by_weekday[day]) / weekday_occurrences[day]
            if weekday_occurrences[day] else 0.0
            for rep in results
        ])
        for day in range(7)
    ]
    return SimulationRunReport(
        model_name=MODEL_NAME,
        model_version=MODEL_VERSION,
        scenario_id=effective_model.scenario_id,
        policy_id=effective_model.policy_id,
        horizon_days=effective_model.horizon_days,
        calendar_start_weekday_index=start_weekday,
        weekday_occurrence_counts=weekday_occurrences,
        replications=replications,
        base_seed=base_seed,
        data_provenance=effective_model.data_provenance,
        input_sha256=_input_hash(effective_model),
        aggregate_metrics=aggregate,
        per_listing_aggregates=per_listing_aggregates,
        per_asset_aggregates=per_asset_aggregates,
        hourly_arrival_aggregates=hourly_arrival_aggregates,
        weekday_arrival_aggregates=weekday_arrival_aggregates,
        replication_results=results,
        limitations=LIMITATIONS,
    )


def compare_policies(
    policies: list[EventSimulationConfig],
    *,
    replications: int = 100,
    seed: int | None = None,
) -> PolicyComparisonReport:
    if len(policies) < 2:
        raise ValueError("at least two policies are required for comparison")
    policy_ids = [x.policy_id for x in policies]
    if len(policy_ids) != len(set(policy_ids)):
        raise ValueError("policy_id values must be unique in a comparison")
    first = policies[0]
    first_arrivals = {
        x.segment_id: (
            float(x.arrivals_per_day), tuple(float(v) for v in x.hourly_arrival_multipliers),
            tuple(float(v) for v in x.weekday_arrival_multipliers), int(x.start_weekday_index),
        )
        for x in first.segments
    }
    for policy in policies[1:]:
        if policy.horizon_days != first.horizon_days:
            raise ValueError("all policies must use the same horizon")
        arrivals = {
            x.segment_id: (
                float(x.arrivals_per_day), tuple(float(v) for v in x.hourly_arrival_multipliers),
                tuple(float(v) for v in x.weekday_arrival_multipliers), int(x.start_weekday_index),
            )
            for x in policy.segments
        }
        if arrivals != first_arrivals:
            raise ValueError(
                "all policies must use identical segment arrival rates and temporal profiles for common random numbers"
            )
    base_seed = int(first.seed if seed is None else seed)
    reports = [run_simulation(p, replications=replications, seed=base_seed) for p in policies]
    baseline = reports[0]
    differences: dict[str, dict[str, float]] = {}
    for report in reports[1:]:
        differences[report.policy_id] = {
            key: float(report.aggregate_metrics[key].mean - baseline.aggregate_metrics[key].mean)
            for key in baseline.aggregate_metrics
        }
    return PolicyComparisonReport(
        model_name=MODEL_NAME,
        model_version=MODEL_VERSION,
        replications=replications,
        base_seed=base_seed,
        policies=reports,
        mean_differences_vs_first_policy=differences,
        common_random_numbers=True,
    )
