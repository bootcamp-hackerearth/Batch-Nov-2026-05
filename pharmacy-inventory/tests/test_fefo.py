from datetime import datetime, timedelta, timezone
import pytest

from dispense.fefo import dispense_medication


INDIA_TZ = timezone(timedelta(hours=5, minutes=30))
REFERENCE_NOW = datetime(2026, 12, 1, 10, 0, tzinfo=INDIA_TZ)


def build_test_data():
    """Create sample records using the TDD data model."""
    return {
        "product": [
            {
                "product_id": "PROD-STD",
                "name": "Standard Medicine",
                "form": "tablet",
                "strength": "500mg",
                "controlled_schedule": None,
                "standard_unit": "tablet",
            },
            {
                "product_id": "PROD-CTRL",
                "name": "Controlled Substance",
                "form": "injection",
                "strength": "10mg",
                "controlled_schedule": "X",
                "standard_unit": "ml",
            },
        ],
        "batch": [
            {
                "batch_id": "BATCH-EXP-YESTERDAY",
                "product_id": "PROD-STD",
                "lot_number": "LOT-YEST",
                "expiry_date": "2026-11-30",
                "received_at": "2026-11-20T09:00:00+05:30",
                "quantity_on_hand": 50,
                "location": "Pharmacy",
                "status": "available",
            },
            {
                "batch_id": "BATCH-EXP-TODAY",
                "product_id": "PROD-STD",
                "lot_number": "LOT-TODAY",
                "expiry_date": "2026-12-01",
                "received_at": "2026-11-20T09:00:00+05:30",
                "quantity_on_hand": 40,
                "location": "Pharmacy",
                "status": "available",
            },
            {
                "batch_id": "BATCH-QUARANTINED",
                "product_id": "PROD-STD",
                "lot_number": "LOT-QUAR",
                "expiry_date": "2027-02-01",
                "received_at": "2026-11-20T09:00:00+05:30",
                "quantity_on_hand": 30,
                "location": "Pharmacy",
                "status": "quarantined",
            },
            {
                "batch_id": "BATCH-60D",
                "product_id": "PROD-STD",
                "lot_number": "LOT-60D",
                "expiry_date": "2027-01-30",
                "received_at": "2026-11-20T09:00:00+05:30",
                "quantity_on_hand": 5,
                "location": "Pharmacy",
                "status": "available",
            },
            {
                "batch_id": "BATCH-200D",
                "product_id": "PROD-STD",
                "lot_number": "LOT-200D",
                "expiry_date": "2027-06-19",
                "received_at": "2026-11-20T09:00:00+05:30",
                "quantity_on_hand": 25,
                "location": "Pharmacy",
                "status": "available",
            },
            {
                "batch_id": "BATCH-CTRL-1",
                "product_id": "PROD-CTRL",
                "lot_number": "LOT-C1",
                "expiry_date": "2027-05-01",
                "received_at": "2026-11-20T09:00:00+05:30",
                "quantity_on_hand": 20,
                "location": "Pharmacy",
                "status": "available",
            },
        ],
        "medication_order": [
            {
                "order_id": "ORD-STD-1",
                "patient_id": "PAT-1",
                "product_id": "PROD-STD",
                "dose": 5,
                "unit": "tablet",
                "route": "PO",
                "scheduled_time": "2026-12-01T10:00:00+05:30",
                "status": "active",
            },
            {
                "order_id": "ORD-CTRL-1",
                "patient_id": "PAT-2",
                "product_id": "PROD-CTRL",
                "dose": 4,
                "unit": "ml",
                "route": "IV",
                "scheduled_time": "2026-12-01T10:00:00+05:30",
                "status": "active",
            },
        ],
        "movement": [],
        "controlled_ledger": [
            {
                "entry_id": "LED-INITIAL",
                "product_id": "PROD-CTRL",
                "location": "Pharmacy",
                "movement_id": "MOV-INITIAL",
                "running_balance": 20,
            }
        ],
    }


def get_batch(data, batch_id):
    for batch in data["batch"]:
        if batch["batch_id"] == batch_id:
            return batch

    raise AssertionError(f"Batch {batch_id} not found")


def test_t02_fefo_dispenses_from_earliest_valid_batch():
    """T-02 / R-02: Dispense from the batch with the earliest valid expiry date."""
    data = build_test_data()

    movements = dispense_medication(
        data=data,
        order_id="ORD-STD-1",
        quantity=5,
        actor_id="STAFF-1",
        current_time=REFERENCE_NOW,
    )

    assert len(movements) == 1
    assert movements[0]["batch_id"] == "BATCH-60D"
    assert movements[0]["type"] == "dispense"
    assert movements[0]["quantity"] == -5
    assert movements[0]["order_id"] == "ORD-STD-1"
    assert movements[0]["actor_id"] == "STAFF-1"

    assert get_batch(data, "BATCH-EXP-YESTERDAY")["quantity_on_hand"] == 50
    assert get_batch(data, "BATCH-EXP-TODAY")["quantity_on_hand"] == 40
    assert get_batch(data, "BATCH-QUARANTINED")["quantity_on_hand"] == 30
    assert get_batch(data, "BATCH-60D")["quantity_on_hand"] == 0
    assert get_batch(data, "BATCH-60D")["status"] == "empty"
    assert get_batch(data, "BATCH-200D")["quantity_on_hand"] == 25

    assert len(data["movement"]) == 1


def test_r03_expired_and_quarantined_batches_are_skipped():
    """R-03: Expired and quarantined batches must never be dispensed."""
    data = build_test_data()

    movements = dispense_medication(
        data=data,
        order_id="ORD-STD-1",
        quantity=5,
        actor_id="STAFF-1",
        current_time=REFERENCE_NOW,
    )

    used_batch_ids = []

    for movement in movements:
        used_batch_ids.append(movement["batch_id"])

    assert "BATCH-EXP-YESTERDAY" not in used_batch_ids
    assert "BATCH-EXP-TODAY" not in used_batch_ids
    assert "BATCH-QUARANTINED" not in used_batch_ids


def test_r07_near_expiry_batch_is_still_dispensable():
    """R-07: A near-expiry batch can still be dispensed."""
    data = build_test_data()

    data["batch"].append(
        {
            "batch_id": "BATCH-15D-NEAR",
            "product_id": "PROD-STD",
            "lot_number": "LOT-15D",
            "expiry_date": "2026-12-16",
            "received_at": "2026-11-20T09:00:00+05:30",
            "quantity_on_hand": 10,
            "location": "Pharmacy",
            "status": "near_expiry",
        }
    )

    movements = dispense_medication(
        data=data,
        order_id="ORD-STD-1",
        quantity=3,
        actor_id="STAFF-1",
        current_time=REFERENCE_NOW,
    )

    assert len(movements) == 1
    assert movements[0]["batch_id"] == "BATCH-15D-NEAR"
    assert movements[0]["quantity"] == -3
    assert get_batch(data, "BATCH-15D-NEAR")["quantity_on_hand"] == 7


def test_dispense_splits_quantity_across_fefo_batches():
    """R-02: Dispensing continues with the next batch when the first runs out."""
    data = build_test_data()

    movements = dispense_medication(
        data=data,
        order_id="ORD-STD-1",
        quantity=8,
        actor_id="STAFF-1",
        current_time=REFERENCE_NOW,
    )

    assert len(movements) == 2

    assert movements[0]["batch_id"] == "BATCH-60D"
    assert movements[0]["quantity"] == -5

    assert movements[1]["batch_id"] == "BATCH-200D"
    assert movements[1]["quantity"] == -3

    assert get_batch(data, "BATCH-60D")["quantity_on_hand"] == 0
    assert get_batch(data, "BATCH-60D")["status"] == "empty"
    assert get_batch(data, "BATCH-200D")["quantity_on_hand"] == 22

    assert len(data["movement"]) == 2


def test_controlled_product_dispense_writes_ledger_entry():
    """F-03 / F-06: Controlled dispensing must update the controlled ledger."""
    data = build_test_data()

    movements = dispense_medication(
        data=data,
        order_id="ORD-CTRL-1",
        quantity=4,
        actor_id="STAFF-2",
        current_time=REFERENCE_NOW,
    )

    assert len(movements) == 1
    assert len(data["controlled_ledger"]) == 2

    latest_entry = data["controlled_ledger"][-1]

    assert latest_entry["product_id"] == "PROD-CTRL"
    assert latest_entry["location"] == "Pharmacy"
    assert latest_entry["movement_id"] == movements[0]["movement_id"]
    assert latest_entry["running_balance"] == 16

    assert get_batch(data, "BATCH-CTRL-1")["quantity_on_hand"] == 16


def test_non_controlled_product_does_not_update_controlled_ledger():
    """Only controlled products should create controlled ledger entries."""
    data = build_test_data()

    original_ledger_count = len(data["controlled_ledger"])

    dispense_medication(
        data=data,
        order_id="ORD-STD-1",
        quantity=2,
        actor_id="STAFF-1",
        current_time=REFERENCE_NOW,
    )

    assert len(data["controlled_ledger"]) == original_ledger_count


def test_non_active_order_is_rejected():
    """F-03: Dispensing is allowed only against an active order."""
    data = build_test_data()
    data["medication_order"][0]["status"] = "cancelled"

    with pytest.raises(ValueError):
        dispense_medication(
            data=data,
            order_id="ORD-STD-1",
            quantity=5,
            actor_id="STAFF-1",
            current_time=REFERENCE_NOW,
        )

    assert len(data["movement"]) == 0
    assert get_batch(data, "BATCH-60D")["quantity_on_hand"] == 5


def test_insufficient_available_stock_is_rejected():
    """Reject dispensing when available stock cannot cover the requested quantity."""
    data = build_test_data()

    with pytest.raises(ValueError):
        dispense_medication(
            data=data,
            order_id="ORD-STD-1",
            quantity=999,
            actor_id="STAFF-1",
            current_time=REFERENCE_NOW,
        )

    assert len(data["movement"]) == 0
    assert get_batch(data, "BATCH-60D")["quantity_on_hand"] == 5
    assert get_batch(data, "BATCH-200D")["quantity_on_hand"] == 25


def test_zero_quantity_is_rejected_without_changing_stock():
    """A zero quantity must not be dispensed."""
    data = build_test_data()

    with pytest.raises(ValueError):
        dispense_medication(
            data=data,
            order_id="ORD-STD-1",
            quantity=0,
            actor_id="STAFF-1",
            current_time=REFERENCE_NOW,
        )

    assert len(data["movement"]) == 0
    assert get_batch(data, "BATCH-60D")["quantity_on_hand"] == 5


def test_negative_quantity_is_rejected_without_changing_stock():
    """A negative quantity must not be dispensed."""
    data = build_test_data()

    with pytest.raises(ValueError):
        dispense_medication(
            data=data,
            order_id="ORD-STD-1",
            quantity=-5,
            actor_id="STAFF-1",
            current_time=REFERENCE_NOW,
        )

    assert len(data["movement"]) == 0
    assert get_batch(data, "BATCH-60D")["quantity_on_hand"] == 5

def test_fefo_uses_received_at_when_expiry_dates_are_same():
    data = build_test_data()

    data["batch"].append({
        "batch_id": "BATCH-SAME-EXP-1",
        "product_id": "PROD-STD",
        "lot_number": "LOT-SAME-1",
        "expiry_date": "2027-01-30",
        "received_at": "2026-09-01T09:00:00+05:30",
        "quantity_on_hand": 5,
        "location": "Pharmacy",
        "status": "available"
    })

    data["batch"].append({
        "batch_id": "BATCH-SAME-EXP-2",
        "product_id": "PROD-STD",
        "lot_number": "LOT-SAME-2",
        "expiry_date": "2027-01-30",
        "received_at": "2026-09-02T09:00:00+05:30",
        "quantity_on_hand": 5,
        "location": "Pharmacy",
        "status": "available"
    })

    movements = dispense_medication(
        data=data,
        order_id="ORD-STD-1",
        quantity=2,
        actor_id="STAFF-1",
        current_time=REFERENCE_NOW
    )

    assert movements[0]["batch_id"] == "BATCH-SAME-EXP-1"
