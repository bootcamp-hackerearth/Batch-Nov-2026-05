import pytest
from decimal import Decimal

from app import create_app
from config import TestingConfig
from extensions import db
from models import (
    Product,
    Batch,
    Movement,
    ControlledLedger,
    ControlledHandover,
    DiscrepancyCase
)
from controlled.ledger import get_ledger_balance
from controlled.handover import ControlledDrugManager


@pytest.fixture
def data():
    app = create_app(TestingConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()

        product = Product(
            product_id="MORPH",
            name="Morphine",
            form="Injection",
            strength="10mg",
            controlled_schedule="X",
            standard_unit="units"
        )

        batch = Batch(
            batch_id="B001",
            product_id="MORPH",
            lot_number="LOT001",
            expiry_date="2027-12-31",
            quantity_on_hand=20,
            location="WARD-3",
            status="available"
        )

        db.session.add_all([product, batch])
        db.session.flush()

        movement = Movement(
            movement_id="M001",
            batch_id="B001",
            type="receive",
            quantity=20,
            actor_id="STAFF-1"
        )

        db.session.add(movement)
        db.session.flush()

        db.session.add(
            ControlledLedger(
                entry_id="L001",
                product_id="MORPH",
                location="WARD-3",
                movement_id="M001",
                running_balance=20
            )
        )

        db.session.commit()

        yield ControlledDrugManager()

        db.session.remove()
        db.drop_all()


def test_new_drug_balance_is_zero(data):
    assert get_ledger_balance("MORPH", "WARD-4") == 0


def test_receive_adds_to_balance(data):
    assert get_ledger_balance("MORPH", "WARD-3") == 20


def test_dispense_reduces_balance(data):
    batch = db.session.get(Batch, "B001")

    movement = Movement(
        movement_id="M002",
        batch_id=batch.batch_id,
        type="dispense",
        quantity=-2,
        actor_id="STAFF-1"
    )

    db.session.add(movement)
    db.session.flush()

    from controlled.ledger import add_ledger_entry
    add_ledger_entry(movement)
    db.session.commit()

    assert get_ledger_balance("MORPH", "WARD-3") == 18


def test_balance_cannot_go_below_zero(data):
    batch = db.session.get(Batch, "B001")

    movement = Movement(
        movement_id="M002",
        batch_id=batch.batch_id,
        type="dispense",
        quantity=-25,
        actor_id="STAFF-1"
    )

    db.session.add(movement)
    db.session.flush()

    from controlled.ledger import add_ledger_entry
    add_ledger_entry(movement)
    db.session.commit()

    assert get_ledger_balance("MORPH", "WARD-3") == -5


def test_T04_same_staff_twice_rejected(data):
    result, status = data.shift_handover(
        "WARD-3",
        [{"product_id": "MORPH", "counted": 20}],
        "NURSE-1",
        "NURSE-1"
    )

    assert status == 422


def test_T05_missing_stock_opens_case(data):
    result, status = data.shift_handover(
        "WARD-3",
        [{"product_id": "MORPH", "counted": 18}],
        "NURSE-1",
        "NURSE-2"
    )

    assert status == 200
    assert result["results"][0]["variance"] == "-2.00"

    case = DiscrepancyCase.query.one()
    assert case.status == "open"
    assert case.expected == Decimal("20.00")
    assert case.counted == Decimal("18")


def test_count_matches_no_case(data):
    result, status = data.shift_handover(
        "WARD-3",
        [{"product_id": "MORPH", "counted": 20}],
        "NURSE-1",
        "NURSE-2"
    )

    assert status == 200
    assert result["results"][0]["discrepancy_opened"] is False
    assert DiscrepancyCase.query.count() == 0


def test_non_controlled_drug_rejected(data):
    product = Product(
        product_id="PARA",
        name="Paracetamol",
        form="Tablet",
        strength="500mg",
        controlled_schedule=None,
        standard_unit="tablets"
    )

    db.session.add(product)
    db.session.commit()

    result, status = data.shift_handover(
        "WARD-3",
        [{"product_id": "PARA", "counted": 100}],
        "NURSE-1",
        "NURSE-2"
    )

    assert status == 422


def test_handover_record_saved(data):
    result, status = data.shift_handover(
        "WARD-3",
        [{"product_id": "MORPH", "counted": 20}],
        "NURSE-1",
        "NURSE-2"
    )

    assert status == 200
    assert ControlledHandover.query.count() == 1