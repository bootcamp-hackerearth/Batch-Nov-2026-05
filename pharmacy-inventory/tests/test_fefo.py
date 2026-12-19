
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal
import uuid

import pytest

from app import create_app
from config import TestingConfig
from extensions import db
from models import Product, Batch, MedicationOrder, Movement, ControlledLedger


@pytest.fixture
def client():
    app = create_app(TestingConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()

        with app.test_client() as test_client:
            yield test_client

        db.session.remove()
        db.drop_all()


def create_product(controlled_schedule=None):
    product = Product(
        product_id="P-FEFO",
        name="Test Medicine",
        form="tablet",
        strength="500mg",
        controlled_schedule=controlled_schedule,
        standard_unit="tablet"
    )
    db.session.add(product)
    db.session.commit()


def create_order(status="active"):
    order = MedicationOrder(
        order_id="ORD-FEFO",
        patient_id="PAT-001",
        product_id="P-FEFO",
        dose=5,
        unit="tablet",
        route="PO",
        scheduled_time=datetime(2026, 12, 18, 10, 0),
        status=status
    )
    db.session.add(order)
    db.session.commit()


def create_batch(batch_id, expiry_date, quantity, status="available",
                 received_at=None, location="Pharmacy"):
    batch = Batch(
        batch_id=batch_id,
        product_id="P-FEFO",
        lot_number=f"LOT-{batch_id}",
        expiry_date=expiry_date,
        quantity_on_hand=quantity,
        location=location,
        status=status
    )

    if received_at is not None:
        batch.received_at = received_at

    db.session.add(batch)
    db.session.commit()
    return batch


def dispense(client, quantity):
    return client.post("/api/v1/dispense", json={
        "order_id": "ORD-FEFO",
        "quantity": quantity,
        "actor_id": "STAFF-1"
    })


def test_fefo_uses_earliest_valid_expiry_batch(client):

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    create_product()
    create_order()

    create_batch("B-EXPIRED", today - timedelta(days=2), 50)
    create_batch("B-TODAY", today, 40)
    create_batch("B-QUAR", today + timedelta(days=13), 30, "quarantined")
    create_batch("B-EARLY", today + timedelta(days=1), 5)
    create_batch("B-LATE", today + timedelta(days=42), 25)

    response = dispense(client, 5)

    assert response.status_code == 200
    movements = response.get_json()["movements"]

    assert len(movements) == 1
    assert movements[0]["batch_id"] == "B-EARLY"
    assert Decimal(movements[0]["quantity"]) == Decimal("-5")

    assert db.session.get(Batch, "B-EARLY").quantity_on_hand == 0
    assert db.session.get(Batch, "B-EARLY").status == "empty"
    assert db.session.get(Batch, "B-LATE").quantity_on_hand == 25


def test_expired_and_quarantined_batches_are_skipped(client):
    create_product()
    create_order()

    create_batch("B-EXPIRED", date(2026, 12, 17), 10)
    create_batch("B-TODAY", date(2026, 12, 18), 10)
    create_batch("B-QUAR", date(2027, 1, 1), 10, "quarantined")
    create_batch("B-VALID", date(2026, 12, 20), 10)

    response = dispense(client, 2)

    assert response.status_code == 200
    used_batches = [
        item["batch_id"] for item in response.get_json()["movements"]
    ]

    assert used_batches == ["B-VALID"]


def test_near_expiry_batch_can_be_dispensed(client):
    create_product()
    create_order()

    create_batch(
        "B-NEAR", date(2026, 12, 25), 10, "near_expiry"
    )

    response = dispense(client, 3)

    assert response.status_code == 200
    assert response.get_json()["movements"][0]["batch_id"] == "B-NEAR"
    assert db.session.get(Batch, "B-NEAR").quantity_on_hand == 7


def test_dispensing_splits_quantity_across_fefo_batches(client):
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    create_product()
    create_order()

    create_batch("B-FIRST", today + timedelta(days=1), 5)
    create_batch("B-SECOND", today + timedelta(days=2), 25)

    response = dispense(client, 8)

    assert response.status_code == 200
    movements = response.get_json()["movements"]

    assert len(movements) == 2
    assert movements[0]["batch_id"] == "B-FIRST"
    assert Decimal(movements[0]["quantity"]) == Decimal("-5")
    assert movements[1]["batch_id"] == "B-SECOND"
    assert Decimal(movements[1]["quantity"]) == Decimal("-3")

    assert db.session.get(Batch, "B-FIRST").quantity_on_hand == 0
    assert db.session.get(Batch, "B-SECOND").quantity_on_hand == 22


def test_controlled_dispensing_updates_ledger(client):
    create_product(controlled_schedule="X")
    create_order()

    batch = create_batch("B-CTRL", date(2027, 1, 1), 20)

    initial_movement = Movement(
        movement_id=str(uuid.uuid4()),
        batch_id=batch.batch_id,
        type="receive",
        quantity=20,
        actor_id="STAFF-1"
    )
    db.session.add(initial_movement)
    db.session.flush()

    db.session.add(ControlledLedger(
        entry_id=str(uuid.uuid4()),
        product_id="P-FEFO",
        location="Pharmacy",
        movement_id=initial_movement.movement_id,
        running_balance=20
    ))
    db.session.commit()

    response = dispense(client, 4)

    assert response.status_code == 200
    ledger_entries = ControlledLedger.query.all()

    assert len(ledger_entries) == 2

    dispense_movement_id = response.get_json()["movements"][0]["movement_id"]

    dispense_entry = next(
        entry for entry in ledger_entries
        if entry.movement_id == dispense_movement_id
    )

    assert dispense_entry.running_balance == 16
    assert db.session.get(Batch, "B-CTRL").quantity_on_hand == 16


def test_non_controlled_dispensing_does_not_create_ledger(client):
    create_product()
    create_order()
    create_batch("B-STD", date(2027, 1, 1), 20)

    response = dispense(client, 2)

    assert response.status_code == 200
    assert ControlledLedger.query.count() == 0


def test_non_active_order_is_rejected(client):
    create_product()
    create_order(status="cancelled")
    create_batch("B-STD", date(2027, 1, 1), 20)

    response = dispense(client, 5)

    assert response.status_code == 409
    assert db.session.get(Batch, "B-STD").quantity_on_hand == 20
    assert Movement.query.count() == 0


def test_insufficient_stock_is_rejected(client):
    create_product()
    create_order()
    create_batch("B-STD", date(2027, 1, 1), 5)

    response = dispense(client, 10)

    assert response.status_code == 409
    assert db.session.get(Batch, "B-STD").quantity_on_hand == 5
    assert Movement.query.count() == 0


@pytest.mark.parametrize("quantity", [0, -5])
def test_invalid_quantity_is_rejected(client, quantity):
    create_product()
    create_order()
    create_batch("B-STD", date(2027, 1, 1), 20)

    response = dispense(client, quantity)

    assert response.status_code == 422
    assert db.session.get(Batch, "B-STD").quantity_on_hand == 20
    assert Movement.query.count() == 0


def test_fefo_uses_received_at_when_expiry_dates_match(client):
    create_product()
    create_order()

    create_batch(
        "B-OLDER", date(2027, 1, 30), 5,
        received_at=datetime(2026, 9, 1, 9, 0)
    )
    create_batch(
        "B-NEWER", date(2027, 1, 30), 5,
        received_at=datetime(2026, 9, 2, 9, 0)
    )

    response = dispense(client, 2)

    assert response.status_code == 200
    assert response.get_json()["movements"][0]["batch_id"] == "B-OLDER"
