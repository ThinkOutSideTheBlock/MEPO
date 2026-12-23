from __future__ import annotations

import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from mepo.operations.inventory_reconciliation import (
    InventoryProcurementSnapshot,
    InventoryReconciliationConfig,
    reconcile_inventory_procurement,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/synthetic/inventory_reconciliation/snapshot_0_25_1.json"


def payload():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def result():
    return reconcile_inventory_procurement(payload())


def position_by_key(output):
    return {(x.item_type, x.item_id, x.location_id): x for x in output.inventory_positions}


def po_by_id(output):
    return {x.po_line_id: x for x in output.purchase_order_line_states}


def test_platform_inventory_counts_and_available_stock_are_reconciled():
    output = result()
    row = position_by_key(output)[("spare_part", "OXY-FILTER", "DEPOT-A")]
    assert row.physical_count_units == 12
    assert row.book_on_hand_units == 12
    assert row.stock_variance_units == 0
    assert row.serviceable_units == 10
    assert row.quarantined_units == 1
    assert row.damaged_units == 1
    assert row.active_reserved_units == 3
    assert row.available_to_allocate_units == 7


def test_released_reservations_do_not_reduce_available_stock():
    output = result()
    row = position_by_key(output)[("spare_part", "OXY-FILTER", "DEPOT-A")]
    assert row.active_reserved_units == 3
    assert row.available_to_allocate_units == 7


def test_goods_receipts_are_not_added_to_snapshot_inventory_again():
    output = result()
    row = position_by_key(output)[("spare_part", "OXY-FILTER", "DEPOT-A")]
    po = po_by_id(output)["PO-100-01"]
    assert po.accepted_units == 5
    assert po.posted_to_inventory_units == 5
    assert row.book_on_hand_units == 12
    assert row.physical_count_units == 12


def test_partial_shipment_and_partial_receipt_are_separately_carried():
    po = po_by_id(result())["PO-100-01"]
    assert po.ordered_units == 20
    assert po.cancelled_units == 2
    assert po.shipped_units == 10
    assert po.received_units == 6
    assert po.open_to_ship_units == 8
    assert po.in_transit_units == 4
    assert po.accepted_units == 5
    assert po.inspection_hold_units == 1
    assert po.procurement_status == "delayed"


def test_delayed_order_is_reported_without_marking_it_overdue_when_revised_eta_is_future():
    output = result()
    po = po_by_id(output)["PO-100-01"]
    assert po.procurement_status == "delayed"
    assert po.is_overdue is False
    assert any(x.code == "delayed_purchase_order" for x in output.diagnostics)
    assert not any(x.code == "overdue_purchase_order" for x in output.diagnostics)


def test_physical_book_variance_is_reported_without_automatic_adjustment():
    data = payload()
    data["inventory_balances"][0]["book_on_hand_units"] = 15
    output = reconcile_inventory_procurement(data)
    row = position_by_key(output)[("spare_part", "OXY-FILTER", "DEPOT-A")]
    assert row.stock_variance_units == -3
    assert row.book_on_hand_units == 15
    assert any(x.code == "physical_stock_variance" for x in output.diagnostics)


def test_count_variance_tolerance_is_part_of_config_and_hash():
    data = payload()
    data["inventory_balances"][0]["book_on_hand_units"] = 13
    strict = reconcile_inventory_procurement(data)
    tolerant = reconcile_inventory_procurement(data, config={"count_variance_tolerance_units": 1})
    assert strict.config_hash != tolerant.config_hash
    assert any(x.code == "physical_stock_variance" for x in strict.diagnostics)
    assert not any(x.code == "physical_stock_variance" for x in tolerant.diagnostics)


def test_over_reservation_is_an_error_and_available_stock_is_floored_at_zero():
    data = payload()
    data["reservations"].append({
        "reservation_id": "RES-003", "item_id": "OXY-FILTER", "item_type": "spare_part",
        "location_id": "DEPOT-A", "quantity_units": 9, "status": "active",
        "source_note": "Synthetic over-reservation case.",
    })
    output = reconcile_inventory_procurement(data)
    row = position_by_key(output)[("spare_part", "OXY-FILTER", "DEPOT-A")]
    assert row.active_reserved_units == 12
    assert row.available_to_allocate_units == 0
    assert row.over_reserved_units == 2
    assert any(x.code == "over_reserved_stock" and x.severity == "error" for x in output.diagnostics)


def test_failed_supplier_quantity_is_excluded_from_open_pipeline_and_reported():
    data = payload()
    po = data["purchase_order_lines"][1]
    po["failed_units"] = 3
    output = reconcile_inventory_procurement(data)
    state = po_by_id(output)["PO-101-01"]
    assert state.supplier_failed_units == 3
    assert state.open_to_ship_units == 0
    assert state.procurement_status == "failed"
    assert any(x.code == "supplier_failed_open_order_quantity" for x in output.diagnostics)


def test_over_shipment_is_diagnostic_not_silently_clipped():
    data = payload()
    data["shipments"][0]["shipped_units"] = 25
    output = reconcile_inventory_procurement(data)
    state = po_by_id(output)["PO-100-01"]
    assert state.over_shipped_units == 7
    assert state.procurement_status == "data_conflict"
    assert any(x.code == "shipment_exceeds_open_order" for x in output.diagnostics)


def test_receipt_above_shipment_is_diagnostic():
    data = payload()
    receipt = data["goods_receipts"][0]
    receipt.update(received_units=11, accepted_units=10, rejected_units=0, inspection_hold_units=1, posted_to_inventory_units=10)
    output = reconcile_inventory_procurement(data)
    state = po_by_id(output)["PO-100-01"]
    assert state.over_received_units == 1
    assert state.procurement_status == "data_conflict"
    assert any(x.code == "receipt_exceeds_shipped_quantity" for x in output.diagnostics)


def test_accepted_but_unposted_receipt_is_reported_not_added_to_stock():
    data = payload()
    data["goods_receipts"][0]["posted_to_inventory_units"] = 2
    output = reconcile_inventory_procurement(data)
    state = po_by_id(output)["PO-100-01"]
    assert state.accepted_not_posted_units == 3
    assert any(x.code == "accepted_receipt_not_posted_to_inventory" for x in output.diagnostics)


def test_overdue_open_po_and_shipment_are_reported():
    data = payload()
    data["purchase_order_lines"][0]["expected_delivery_at"] = "2026-12-22T10:00:00Z"
    data["shipments"][0]["expected_arrival_at"] = "2026-12-22T10:00:00Z"
    output = reconcile_inventory_procurement(data)
    assert any(x.code == "overdue_purchase_order" for x in output.diagnostics)
    assert any(x.code == "overdue_shipment" for x in output.diagnostics)
    assert po_by_id(output)["PO-100-01"].is_overdue is True


def test_duplicate_inventory_key_is_rejected():
    data = payload()
    data["inventory_balances"].append(deepcopy(data["inventory_balances"][0]))
    with pytest.raises(ValidationError, match="one row per item_type/item_id/location_id"):
        InventoryProcurementSnapshot.model_validate(data)


def test_unknown_reservation_item_is_rejected():
    data = payload()
    data["reservations"][0]["item_id"] = "UNKNOWN"
    with pytest.raises(ValidationError, match="unknown inventory item/location"):
        InventoryProcurementSnapshot.model_validate(data)


def test_unknown_shipment_po_line_is_rejected():
    data = payload()
    data["shipments"][0]["po_line_id"] = "UNKNOWN"
    with pytest.raises(ValidationError, match="unknown PO line"):
        InventoryProcurementSnapshot.model_validate(data)


def test_receipt_quantity_partition_must_balance():
    data = payload()
    data["goods_receipts"][0]["accepted_units"] = 4
    with pytest.raises(ValidationError, match="must equal received_units"):
        InventoryProcurementSnapshot.model_validate(data)


def test_snapshot_and_source_timestamps_must_be_timezone_aware():
    data = payload()
    data["inventory_balances"][0]["counted_at"] = "2026-12-23T08:30:00"
    with pytest.raises(ValidationError, match="timezone-aware"):
        InventoryProcurementSnapshot.model_validate(data)


def test_future_source_event_is_rejected():
    data = payload()
    data["shipments"][0]["shipped_at"] = "2026-12-24T10:00:00Z"
    with pytest.raises(ValidationError, match="must not be after snapshot as_of"):
        InventoryProcurementSnapshot.model_validate(data)


def test_hashes_are_reproducible_and_change_when_config_changes():
    one = reconcile_inventory_procurement(payload())
    two = reconcile_inventory_procurement(payload())
    other = reconcile_inventory_procurement(payload(), config={"overdue_grace_hours": 4.0})
    assert one.input_hash == two.input_hash
    assert one.config_hash == two.config_hash
    assert one.config_hash != other.config_hash


def test_published_schemas_validate_snapshot_and_result():
    from jsonschema import Draft202012Validator
    from mepo.operations.inventory_reconciliation import (
        InventoryProcurementReconciliationResult,
    )
    snapshot_schema = json.loads((ROOT / "schemas/operations/inventory_procurement_snapshot.schema.json").read_text())
    result_schema = json.loads((ROOT / "schemas/operations/inventory_procurement_reconciliation_result.schema.json").read_text())
    config_schema = json.loads((ROOT / "schemas/operations/inventory_reconciliation_config.schema.json").read_text())
    assert snapshot_schema == InventoryProcurementSnapshot.model_json_schema(mode="validation")
    assert result_schema == InventoryProcurementReconciliationResult.model_json_schema(mode="validation")
    assert config_schema == InventoryReconciliationConfig.model_json_schema(mode="validation")
    for schema in (snapshot_schema, result_schema, config_schema):
        Draft202012Validator.check_schema(schema)
    source = payload()
    Draft202012Validator(snapshot_schema).validate(source)
    output = reconcile_inventory_procurement(source)
    Draft202012Validator(result_schema).validate(output.model_dump(mode="json"))
    Draft202012Validator(config_schema).validate(InventoryReconciliationConfig().model_dump(mode="json"))


def test_cli_round_trip(tmp_path):
    output = tmp_path / "result.json"
    proc = subprocess.run(
        [sys.executable, "-m", "examples.operations.run_inventory_reconciliation",
         "--input", str(FIXTURE), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    result_payload = json.loads(output.read_text(encoding="utf-8"))
    assert result_payload["inventory_item_count"] == 2
    assert result_payload["purchase_order_line_count"] == 2
    assert result_payload["input_hash"]
    assert "diagnostic_count=" in proc.stdout


def test_inventory_config_schema_uses_standard_numeric_constraints():
    import json
    from pathlib import Path

    import pytest
    from jsonschema import Draft202012Validator
    from pydantic import ValidationError

    from mepo.operations.inventory_reconciliation import InventoryReconciliationConfig

    root = Path(__file__).resolve().parents[1]
    schema_path = (
        root / "schemas/operations/inventory_reconciliation_config.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    field_schema = schema["properties"]["overdue_grace_hours"]
    assert field_schema["minimum"] == 0
    assert "ge" not in field_schema

    validator = Draft202012Validator(schema)
    assert validator.is_valid({"overdue_grace_hours": 0})
    assert validator.is_valid({"overdue_grace_hours": 2.5})
    assert not validator.is_valid({"overdue_grace_hours": -1})
    assert not validator.is_valid({"overdue_grace_hours": True})

    for invalid_value in [-1, True, float("nan"), float("inf")]:
        with pytest.raises(ValidationError):
            InventoryReconciliationConfig(overdue_grace_hours=invalid_value)
