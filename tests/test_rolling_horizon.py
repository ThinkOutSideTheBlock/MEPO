from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from mepo.operations.rolling_horizon import (
    RecommendationRecord,
    RollingHorizonSnapshot,
    RollingHorizonStateDiffInput,
    compare_rolling_horizon_states,
)

ROOT = Path(__file__).resolve().parents[1]
ASSET_FIXTURE = ROOT / "data/synthetic/operational_state/snapshot_0_25.json"
INVENTORY_FIXTURE = ROOT / "data/synthetic/inventory_reconciliation/snapshot_0_25_1.json"


def _base_payloads():
    return (
        json.loads(ASSET_FIXTURE.read_text(encoding="utf-8")),
        json.loads(INVENTORY_FIXTURE.read_text(encoding="utf-8")),
    )


def _snapshot(
    snapshot_id: str,
    as_of: str,
    asset_payload: dict,
    inventory_payload: dict,
    *,
    max_component_age_hours: float | None = 48.0,
):
    assets = deepcopy(asset_payload)
    inventory = deepcopy(inventory_payload)
    assets["snapshot_id"] = f"{snapshot_id}-OPS"
    assets["as_of"] = as_of
    inventory["snapshot_id"] = f"{snapshot_id}-INV"
    inventory["as_of"] = as_of
    return {
        "snapshot_id": snapshot_id,
        "cutoff_at": as_of,
        "operational_state_snapshot": assets,
        "inventory_procurement_snapshot": inventory,
        "max_component_age_hours": max_component_age_hours,
    }


def _pair(*, remove_asset_from_current: bool = False, no_rentals: bool = False):
    asset, inventory = _base_payloads()
    if no_rentals:
        asset["rentals"] = []
    previous_inventory = deepcopy(inventory)
    previous_inventory["goods_receipts"] = []
    for row in previous_inventory["inventory_balances"]:
        row["counted_at"] = "2026-12-22T08:30:00Z"
        if row["item_id"] == "OXY-FILTER":
            row.update(
                book_on_hand_units=7,
                serviceable_units=5,
                quarantined_units=1,
                damaged_units=1,
                inspection_hold_units=0,
            )
    for row in previous_inventory["purchase_order_lines"]:
        row["expected_delivery_at"] = "2026-12-22T10:00:00Z"
    for row in previous_inventory["shipments"]:
        row["expected_arrival_at"] = "2026-12-22T10:00:00Z"
    previous = _snapshot(
        "PAIR-OLD", "2026-12-22T09:00:00Z", asset, previous_inventory
    )
    current_asset = deepcopy(asset)
    if remove_asset_from_current:
        current_asset["assets"] = [
            row for row in current_asset["assets"] if row["asset_id"] != "OXY-005"
        ]
        current_asset["listings"] = [
            row for row in current_asset["listings"] if row["asset_id"] != "OXY-005"
        ]
    current = _snapshot(
        "PAIR-NEW", "2026-12-23T09:00:00Z", current_asset, inventory
    )
    return previous, current


def _recommendation(recommendation_id: str, **updates):
    payload = {
        "recommendation_id": recommendation_id,
        "originating_run_id": f"RUN-{recommendation_id}",
        "action_type": "purchase_spare_part",
        "target_entity_type": "inventory_item",
        "target_entity_id": "OXY-FILTER",
        "item_type": "spare_part",
        "item_id": "OXY-FILTER",
        "location_id": "DEPOT-A",
        "supplier_id": "SUPPLIER-A",
        "quantity_units": 10,
        "planning_window_start_at": "2026-12-24T00:00:00Z",
        "planning_window_end_at": "2026-12-28T00:00:00Z",
        "policy_context_hash": "policy-sha256-a",
        "status": "proposed",
        "source_note": "Synthetic recommendation for duplicate-detection tests.",
    }
    payload.update(updates)
    return payload


def test_future_reservation_becomes_current_reservation_and_asset_status_changes():
    previous, current = _pair()
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-RESERVATION-TRANSITION",
        "previous": previous,
        "current": current,
    })
    asset_changes = [
        row for row in result.state_changes
        if row.entity_type == "asset" and row.entity_key == "OXY-004"
    ]
    assert len(asset_changes) == 1
    assert asset_changes[0].change_type == "modified"
    changed_fields = {row.field_name for row in asset_changes[0].changed_fields}
    assert "effective_status" in changed_fields
    assert "current_reservation_ids" in changed_fields
    assert result.re_rooted_planning_input.readiness_status == "degraded"
    assert any(
        row.code == "confirmed_rental_overlaps_as_of"
        for row in result.re_rooted_planning_input.readiness_reasons
    )
    assert any(
        row.code == "confirmed_rental_overlaps_as_of"
        for row in result.diagnostics
    )


def test_elapsed_state_age_alone_is_not_a_material_asset_change():
    previous, current = _pair(no_rentals=True)
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-AGE-ONLY",
        "previous": previous,
        "current": current,
    })
    asset_changes = [row for row in result.state_changes if row.entity_type == "asset"]
    assert asset_changes == []


def test_missing_current_entity_is_reported_without_inference_of_retirement():
    previous, current = _pair(remove_asset_from_current=True)
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-MISSING-ASSET",
        "previous": previous,
        "current": current,
    })
    missing = [
        row for row in result.state_changes
        if row.entity_type == "asset"
        and row.entity_key == "OXY-005"
        and row.change_type == "missing_from_current_snapshot"
    ]
    assert len(missing) == 1
    assert "OXY-005" not in {
        row.asset_id for row in result.re_rooted_planning_input.platform_owned_asset_states
    }
    assert not any(
        row.entity_key == "OXY-005" and row.change_type == "modified"
        and any(delta.field_name == "effective_status" and delta.current_value == "retired" for delta in row.changed_fields)
        for row in result.state_changes
    )


def test_re_rooted_pipeline_keeps_open_orders_shipments_and_receipts_separate():
    previous, current = _pair()
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-PIPELINE-SEPARATION",
        "previous": previous,
        "current": current,
    })
    planning = result.re_rooted_planning_input
    po = next(row for row in planning.purchase_order_line_states if row.po_line_id == "PO-100-01")
    assert po.open_to_ship_units == 8
    assert po.in_transit_units == 4
    assert len(planning.open_purchase_order_balances) == 2
    assert len(planning.shipment_pipeline) == 1
    assert planning.shipment_pipeline[0].shipment_id == "SHIP-100-A"
    assert planning.shipment_pipeline[0].in_transit_units == 4
    assert len(planning.receipt_pipeline) == 1
    assert planning.receipt_pipeline[0].inspection_hold_units == 1
    assert planning.receipt_pipeline[0].accepted_not_posted_units == 0
    assert any(
        row.entity_type == "shipment"
        and row.entity_key == "SHIP-100-A"
        and row.change_type == "modified"
        for row in result.state_changes
    )
    assert any(
        row.entity_type == "goods_receipt"
        and row.entity_key == "GR-100-A"
        and row.change_type == "added"
        for row in result.state_changes
    )


def test_receipts_are_not_added_again_to_current_on_hand_or_available_stock():
    previous, current = _pair()
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-NO-DOUBLE-COUNT",
        "previous": previous,
        "current": current,
    })
    row = next(
        row for row in result.re_rooted_planning_input.spare_part_positions
        if row.item_id == "OXY-FILTER" and row.location_id == "DEPOT-A"
    )
    assert row.serviceable_units == 10
    assert row.active_reserved_units == 3
    assert row.available_to_allocate_units == 7
    assert row.available_to_allocate_units != 12  # No receipt/pipeline quantity was added.


def test_legacy_planner_adapter_is_explicitly_blocked_and_explains_missing_semantics():
    previous, current = _pair()
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-LEGACY-ADAPTER",
        "previous": previous,
        "current": current,
    })
    assessment = result.re_rooted_planning_input.legacy_spare_planner_compatibility
    assert assessment.status == "blocked"
    assert assessment.automatic_conversion_performed is False
    codes = {row.code for row in assessment.issues}
    assert "safety_stock_policy_missing" in codes
    assert "holding_cost_missing" in codes
    assert "order_type_missing" in codes
    assert "multi_stage_arrival_cohorts_not_representable" in codes
    assert "supplier_economics_not_in_snapshot" in codes


def test_recommendation_fingerprint_detects_reissue_with_a_new_id():
    previous, current = _pair(no_rentals=True)
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-RECOMMENDATION-REISSUE",
        "previous": previous,
        "current": current,
        "previous_recommendations": [_recommendation("REC-OLD")],
        "current_recommendations": [_recommendation("REC-NEW")],
    })
    matches = [
        row for row in result.recommendation_duplicates
        if row.match_type == "duplicate_across_runs"
    ]
    assert len(matches) == 1
    assert matches[0].previous_recommendation_ids == ["REC-OLD"]
    assert matches[0].current_recommendation_ids == ["REC-NEW"]


def test_recommendation_with_different_policy_context_is_not_a_duplicate():
    previous, current = _pair(no_rentals=True)
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-RECOMMENDATION-CONTEXT",
        "previous": previous,
        "current": current,
        "previous_recommendations": [_recommendation("REC-OLD")],
        "current_recommendations": [
            _recommendation("REC-NEW", policy_context_hash="policy-sha256-b")
        ],
    })
    assert result.recommendation_duplicates == []


def test_duplicate_recommendations_within_current_run_are_detected():
    previous, current = _pair(no_rentals=True)
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-RECOMMENDATION-CURRENT-DUPLICATE",
        "previous": previous,
        "current": current,
        "current_recommendations": [
            _recommendation("REC-1", originating_run_id="RUN-CURRENT"),
            _recommendation("REC-2", originating_run_id="RUN-CURRENT"),
        ],
    })
    assert len(result.recommendation_duplicates) == 1
    assert result.recommendation_duplicates[0].match_type == "duplicate_within_current_run"


def test_recommendation_reissued_after_execution_is_flagged_separately():
    previous, current = _pair(no_rentals=True)
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-EXECUTED-REISSUE",
        "previous": previous,
        "current": current,
        "previous_recommendations": [_recommendation("REC-DONE", status="executed")],
        "current_recommendations": [_recommendation("REC-AGAIN")],
    })
    assert len(result.recommendation_duplicates) == 1
    assert result.recommendation_duplicates[0].match_type == "reissued_after_execution"


def test_current_cutoff_must_be_later_than_previous_cutoff():
    previous, current = _pair(no_rentals=True)
    current["cutoff_at"] = previous["cutoff_at"]
    current["operational_state_snapshot"]["as_of"] = previous["cutoff_at"]
    current["inventory_procurement_snapshot"]["as_of"] = previous["cutoff_at"]
    with pytest.raises(ValidationError):
        RollingHorizonStateDiffInput.model_validate({
            "comparison_id": "TEST-NON-ADVANCING-CUTOFF",
            "previous": previous,
            "current": current,
        })


def test_component_as_of_cannot_be_later_than_cutoff():
    asset, inventory = _base_payloads()
    payload = _snapshot("BAD-FUTURE-SOURCE", "2026-12-22T09:00:00Z", asset, inventory)
    payload["inventory_procurement_snapshot"]["as_of"] = "2026-12-22T10:00:00Z"
    with pytest.raises(ValidationError):
        RollingHorizonSnapshot.model_validate(payload)


def test_recommendation_requires_policy_context_and_timezone_aware_window():
    with pytest.raises(ValidationError):
        RecommendationRecord.model_validate(
            _recommendation("REC-NO-POLICY", policy_context_hash=" ")
        )
    with pytest.raises(ValidationError):
        RecommendationRecord.model_validate(
            _recommendation("REC-NAIVE-TIME", planning_window_start_at="2026-12-24T00:00:00")
        )


def test_added_asset_with_data_conflict_keeps_error_severity():
    previous, current = _pair(no_rentals=True)
    asset_snapshot = current["operational_state_snapshot"]
    asset_snapshot["assets"].append({
        "asset_id": "OXY-NEW-CONFLICT",
        "equipment_category": "oxygen_concentrator",
        "supply_channel": "platform_owned",
        "owner_id": None,
        "zone_id": "ZONE-Z",
        "operational_condition": "retired",
        "state_updated_at": "2026-12-23T08:30:00Z",
    })
    asset_snapshot["listings"].append({
        "listing_id": "LIST-NEW-CONFLICT",
        "asset_id": "OXY-NEW-CONFLICT",
        "is_active": True,
        "owner_id": None,
    })
    asset_snapshot["rentals"].append({
        "rental_id": "RENT-NEW-CONFLICT",
        "listing_id": "LIST-NEW-CONFLICT",
        "asset_id": "OXY-NEW-CONFLICT",
        "status": "confirmed",
        "starts_at": "2026-12-23T09:00:00Z",
        "ends_at": "2026-12-25T09:00:00Z",
    })

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-ADDED-ASSET-CONFLICT-SEVERITY",
        "previous": previous,
        "current": current,
    })
    change = next(
        row for row in result.state_changes
        if row.entity_type == "asset" and row.entity_key == "OXY-NEW-CONFLICT"
    )
    assert change.change_type == "added"
    assert change.severity == "error"
    assert result.re_rooted_planning_input.readiness_status == "blocked"


def test_added_inventory_position_with_over_reservation_keeps_error_severity():
    previous, current = _pair(no_rentals=True)
    inventory_snapshot = current["inventory_procurement_snapshot"]
    inventory_snapshot["inventory_balances"].append({
        "item_id": "NEW-SPARE-PART",
        "item_type": "spare_part",
        "location_id": "DEPOT-Z",
        "book_on_hand_units": 1,
        "serviceable_units": 1,
        "quarantined_units": 0,
        "damaged_units": 0,
        "inspection_hold_units": 0,
        "counted_at": "2026-12-23T08:30:00Z",
        "source_note": "Synthetic test position.",
    })
    inventory_snapshot["reservations"].append({
        "reservation_id": "RES-NEW-OVER",
        "item_id": "NEW-SPARE-PART",
        "item_type": "spare_part",
        "location_id": "DEPOT-Z",
        "quantity_units": 2,
        "status": "active",
        "source_note": "Synthetic over-reservation regression case.",
    })

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-ADDED-INVENTORY-CONFLICT-SEVERITY",
        "previous": previous,
        "current": current,
    })
    change = next(
        row for row in result.state_changes
        if row.entity_type == "inventory_position"
        and row.entity_key == '["spare_part","NEW-SPARE-PART","DEPOT-Z"]'
    )
    assert change.change_type == "added"
    assert change.severity == "error"
    assert result.re_rooted_planning_input.readiness_status == "blocked"


def test_added_purchase_order_with_data_conflict_keeps_error_severity():
    previous, current = _pair(no_rentals=True)
    inventory_snapshot = current["inventory_procurement_snapshot"]
    new_po = deepcopy(inventory_snapshot["purchase_order_lines"][1])
    new_po.update(
        purchase_order_id="PO-NEW-CONFLICT",
        po_line_id="PO-NEW-CONFLICT-01",
        ordered_units=1,
        cancelled_units=0,
        failed_units=0,
        source_note="Synthetic over-shipment regression case.",
    )
    inventory_snapshot["purchase_order_lines"].append(new_po)
    new_shipment = deepcopy(inventory_snapshot["shipments"][0])
    new_shipment.update(
        shipment_id="SHIP-NEW-CONFLICT",
        po_line_id="PO-NEW-CONFLICT-01",
        shipped_units=2,
        lost_units=0,
        returned_units=0,
        source_note="Synthetic shipment exceeds new PO quantity.",
    )
    inventory_snapshot["shipments"].append(new_shipment)

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-ADDED-PO-CONFLICT-SEVERITY",
        "previous": previous,
        "current": current,
    })
    change = next(
        row for row in result.state_changes
        if row.entity_type == "purchase_order_line"
        and row.entity_key == "PO-NEW-CONFLICT-01"
    )
    assert change.change_type == "added"
    assert change.severity == "error"
    assert result.re_rooted_planning_input.readiness_status == "blocked"


def test_shipment_eta_change_is_diffed_even_when_in_transit_quantity_is_unchanged():
    previous, current = _pair(no_rentals=True)
    previous["inventory_procurement_snapshot"]["shipments"][0]["expected_arrival_at"] = (
        "2026-12-23T10:00:00Z"
    )
    current["inventory_procurement_snapshot"]["shipments"][0]["expected_arrival_at"] = (
        "2026-12-24T10:00:00Z"
    )

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-SHIPMENT-ETA-DIFF",
        "previous": previous,
        "current": current,
    })
    change = next(
        row for row in result.state_changes
        if row.entity_type == "shipment" and row.entity_key == "SHIP-100-A"
    )
    assert change.change_type == "modified"
    assert any(delta.field_name == "expected_arrival_at" for delta in change.changed_fields)


def test_goods_receipt_disposition_change_is_diffed_independently_of_po_aggregate():
    previous, current = _pair(no_rentals=True)
    current_receipt = deepcopy(current["inventory_procurement_snapshot"]["goods_receipts"][0])
    previous_receipt = deepcopy(current_receipt)
    # The receipt occurred at 2026-12-22T15:00Z.
    # The previous snapshot must therefore have a later cutoff.
    previous_cutoff = "2026-12-22T16:00:00Z"
    previous["cutoff_at"] = previous_cutoff
    previous["operational_state_snapshot"]["as_of"] = previous_cutoff
    previous["inventory_procurement_snapshot"]["as_of"] = previous_cutoff

    # One unit moves from inspection hold to accepted and posted stock.
    previous_receipt.update(
        accepted_units=4,
        inspection_hold_units=2,
        posted_to_inventory_units=4,
    )
    previous["inventory_procurement_snapshot"]["goods_receipts"] = [previous_receipt]

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-GOODS-RECEIPT-DIFF",
        "previous": previous,
        "current": current,
    })
    change = next(
        row for row in result.state_changes
        if row.entity_type == "goods_receipt" and row.entity_key == "GR-100-A"
    )
    changed_fields = {delta.field_name for delta in change.changed_fields}
    assert change.change_type == "modified"
    assert "accepted_units" in changed_fields
    assert "inspection_hold_units" in changed_fields
    assert "posted_to_inventory_units" in changed_fields


def test_equivalent_timestamp_instants_in_different_offsets_do_not_create_diff():
    previous, current = _pair(no_rentals=True)
    previous["inventory_procurement_snapshot"]["shipments"][0]["expected_arrival_at"] = (
        "2026-12-24T10:00:00Z"
    )
    current["inventory_procurement_snapshot"]["shipments"][0]["expected_arrival_at"] = (
        "2026-12-24T12:00:00+02:00"
    )

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-TIMESTAMP-OFFSET-EQUIVALENCE",
        "previous": previous,
        "current": current,
    })
    assert not any(
        row.entity_type == "shipment" and row.entity_key == "SHIP-100-A"
        for row in result.state_changes
    )


@pytest.mark.parametrize("field_name", [
    "max_asset_state_age_hours",
    "max_component_age_hours",
])
def test_boolean_freshness_threshold_is_rejected_before_float_coercion(field_name):
    asset, inventory = _base_payloads()
    payload = _snapshot("BOOL-THRESHOLD", "2026-12-23T09:00:00Z", asset, inventory)
    payload[field_name] = True
    with pytest.raises(ValidationError):
        RollingHorizonSnapshot.model_validate(payload)


def test_current_recommendations_must_belong_to_one_originating_run():
    previous, current = _pair(no_rentals=True)
    with pytest.raises(ValidationError):
        RollingHorizonStateDiffInput.model_validate({
            "comparison_id": "TEST-MIXED-CURRENT-RUNS",
            "previous": previous,
            "current": current,
            "current_recommendations": [
                _recommendation("REC-RUN-A", originating_run_id="RUN-A"),
                _recommendation("REC-RUN-B", originating_run_id="RUN-B"),
            ],
        })


def test_inventory_position_entity_key_uses_canonical_json_array():
    previous, current = _pair(no_rentals=True)
    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-CANONICAL-INVENTORY-KEY",
        "previous": previous,
        "current": current,
    })
    change = next(
        row for row in result.state_changes
        if row.entity_type == "inventory_position"
        and row.entity_key == '["spare_part","OXY-FILTER","DEPOT-A"]'
    )
    assert change.entity_key == '["spare_part","OXY-FILTER","DEPOT-A"]'


def test_distinct_component_timestamps_are_preserved_and_freshness_is_measured():
    previous, current = _pair(no_rentals=True)

    current["operational_state_snapshot"]["as_of"] = "2026-12-23T07:00:00Z"
    current["inventory_procurement_snapshot"]["as_of"] = "2026-12-23T08:45:00Z"
    current["max_component_age_hours"] = 1.0

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-DISTINCT-SOURCE-AS-OF",
        "previous": previous,
        "current": current,
    })

    freshness = {
        row.source_name: row
        for row in result.source_freshness
        if row.snapshot_role == "current"
    }

    operational = freshness["operational_state"]
    inventory = freshness["inventory_procurement"]

    assert operational.age_hours == pytest.approx(2.0)
    assert inventory.age_hours == pytest.approx(0.25)

    assert operational.is_stale is True
    assert inventory.is_stale is False

    assert operational.source_as_of.isoformat() == "2026-12-23T07:00:00+00:00"
    assert inventory.source_as_of.isoformat() == "2026-12-23T08:45:00+00:00"

    planning = result.re_rooted_planning_input
    assert planning.source_age_hours["operational_state"] == pytest.approx(2.0)
    assert planning.source_age_hours["inventory_procurement"] == pytest.approx(0.25)
    assert planning.readiness_status == "degraded"
    assert any(
        row.code == "stale_component_snapshot"
        for row in planning.readiness_reasons
    )


def test_accepted_not_posted_receipt_units_remain_separate_from_on_hand_stock():
    previous, current = _pair(no_rentals=True)

    receipt = current["inventory_procurement_snapshot"]["goods_receipts"][0]
    receipt["posted_to_inventory_units"] = 3

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-ACCEPTED-NOT-POSTED",
        "previous": previous,
        "current": current,
    })

    planning = result.re_rooted_planning_input

    receipt_row = next(
        row for row in planning.receipt_pipeline
        if row.receipt_id == "GR-100-A"
    )

    assert receipt_row.accepted_units == 5
    assert receipt_row.posted_to_inventory_units == 3
    assert receipt_row.accepted_not_posted_units == 2
    assert receipt_row.inspection_hold_units == 1

    position = next(
        row for row in planning.spare_part_positions
        if row.item_id == "OXY-FILTER" and row.location_id == "DEPOT-A"
    )

    assert position.book_on_hand_units == 12
    assert position.physical_count_units == 12
    assert position.serviceable_units == 10
    assert position.available_to_allocate_units == 7


def test_platform_and_independent_assets_and_inventory_types_remain_separate():
    previous, current = _pair(no_rentals=True)

    result = compare_rolling_horizon_states({
        "comparison_id": "TEST-SUPPLY-CHANNEL-SEPARATION",
        "previous": previous,
        "current": current,
    })

    planning = result.re_rooted_planning_input

    platform_ids = {
        row.asset_id for row in planning.platform_owned_asset_states
    }
    independent_ids = {
        row.asset_id for row in planning.independent_owner_asset_states
    }

    assert "OXY-001" in platform_ids
    assert "OXY-002" in independent_ids
    assert platform_ids.isdisjoint(independent_ids)

    assert all(
        row.supply_channel == "platform_owned"
        for row in planning.platform_owned_asset_states
    )
    assert all(
        row.supply_channel == "independent_owner"
        for row in planning.independent_owner_asset_states
    )

    assert all(row.item_type == "spare_part" for row in planning.spare_part_positions)
    assert all(
        row.item_type == "equipment_stock"
        for row in planning.equipment_stock_positions
    )


def test_repeated_comparison_produces_deterministic_hashes_and_ordering():
    previous, current = _pair()

    comparison = {
        "comparison_id": "TEST-DETERMINISTIC-OUTPUT",
        "previous": previous,
        "current": current,
    }

    first = compare_rolling_horizon_states(comparison)
    second = compare_rolling_horizon_states(comparison)

    assert first.input_hash == second.input_hash
    assert first.previous_input_hash == second.previous_input_hash
    assert first.current_input_hash == second.current_input_hash

    first_keys = [
        (row.entity_type, row.entity_key, row.change_type)
        for row in first.state_changes
    ]
    second_keys = [
        (row.entity_type, row.entity_key, row.change_type)
        for row in second.state_changes
    ]

    assert first_keys == second_keys
    assert first_keys == sorted(first_keys)

    first_duplicates = [
        (row.fingerprint, row.match_type)
        for row in first.recommendation_duplicates
    ]
    assert first_duplicates == sorted(first_duplicates)
