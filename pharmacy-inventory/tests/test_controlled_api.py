
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from app import create_app
from config import TestingConfig
from extensions import db
from models import Product, Batch, Movement, ControlledHandover, DiscrepancyCase, ControlledLedger


@pytest.fixture
def client():
    app = create_app(TestingConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()
        db.session.execute(text("""
            CREATE TRIGGER prevent_movement_update
            BEFORE UPDATE ON movement
            FOR EACH ROW
            BEGIN
                SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'Movement records cannot be updated';
            END
        """))

        db.session.execute(text("""
            CREATE TRIGGER prevent_movement_delete
            BEFORE DELETE ON movement
            FOR EACH ROW
            BEGIN
                SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'Movement records cannot be deleted';
            END
        """))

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
        db.session.commit()

        with app.test_client() as test_client:
            yield test_client

        db.session.remove()
        db.drop_all()


def test_T04_same_staff_rejected(client):
    response = client.post(
        "/api/v1/controlled/handover",
        json={
            "location": "WARD-3",
            "staff_1": "NURSE-1",
            "staff_2": "NURSE-1",
            "counts": [{"product_id": "MORPH", "counted": 20}]
        }
    )

    assert response.status_code == 422


def test_T05_stock_variance_creates_discrepancy(client):
    response = client.post(
        "/api/v1/controlled/handover",
        json={
            "location": "WARD-3",
            "staff_1": "NURSE-1",
            "staff_2": "NURSE-2",
            "counts": [{"product_id": "MORPH", "counted": 18}]
        }
    )

    assert response.status_code == 200
    result = response.get_json()["results"][0]

    assert result["expected"] == "20.00"
    assert result["counted"] == "18"
    assert result["variance"] == "-2.00"
    assert result["discrepancy_opened"] is True

def test_positive_stock_variance_creates_discrepancy(client):
    response = client.post(
        "/api/v1/controlled/handover",
        json={
            "location": "WARD-3",
            "staff_1": "NURSE-1",
            "staff_2": "NURSE-2",
            "counts": [{"product_id": "MORPH", "counted": 22}]
        }
    )

    assert response.status_code == 200
    result = response.get_json()["results"][0]

    assert result["expected"] == "20.00"
    assert result["counted"] == "22"
    assert result["variance"] == "2.00"
    assert result["discrepancy_opened"] is True


def test_matching_count_does_not_create_discrepancy(client):
    response = client.post(
        "/api/v1/controlled/handover",
        json={
            "location": "WARD-3",
            "staff_1": "NURSE-1",
            "staff_2": "NURSE-2",
            "counts": [{"product_id": "MORPH", "counted": 20}]
        }
    )

    assert response.status_code == 200
    assert response.get_json()["results"][0]["discrepancy_opened"] is False

from datetime import date


def test_reconciliation_report_contains_handover(client):
    handover_response = client.post(
        "/api/v1/controlled/handover",
        json={
            "location": "WARD-3",
            "staff_1": "NURSE-1",
            "staff_2": "NURSE-2",
            "counts": [{"product_id": "MORPH", "counted": 18}]
        }
    )

    assert handover_response.status_code == 200

    report_response = client.get(
        f"/api/v1/reports/reconciliation?date={date.today().isoformat()}"
    )

    assert report_response.status_code == 200

    result = report_response.get_json()

    assert result["total_records"] == 1
    assert result["total_discrepancies"] == 1
    assert result["report"][0]["product_id"] == "MORPH"
    assert result["report"][0]["variance"] == "-2.00"

def test_T07_movement_update_is_blocked(client):
    movement = db.session.get(Movement, "M001")

    movement.quantity = 19

    with pytest.raises(DBAPIError):
        db.session.commit()

    db.session.rollback()

    movement = db.session.get(Movement, "M001")
    assert float(movement.quantity) == 20


def test_T07_movement_delete_is_blocked(client):
    movement = db.session.get(Movement, "M001")

    db.session.delete(movement)

    with pytest.raises(DBAPIError):
        db.session.commit()

    db.session.rollback()

    movement = db.session.get(Movement, "M001")
    assert movement is not None

def test_adjustment_decreases_stock_and_records_reason(client):
    response = client.post(
        "/api/v1/batches/B001/adjust",
        json={
            "quantity": -2,
            "reason": "Physical stock count correction",
            "actor_id": "STAFF-1"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["quantity_on_hand"] == "18.00"

    batch = db.session.get(Batch, "B001")
    assert float(batch.quantity_on_hand) == 18

    original_movement = db.session.get(Movement, "M001")
    adjustment = Movement.query.filter_by(type="adjust").one()

    assert original_movement.quantity == 20
    assert adjustment.quantity == -2
    assert adjustment.reason == "Physical stock count correction"
    ledger_entry = ControlledLedger.query.filter_by(
    movement_id=adjustment.movement_id
    ).one()

    assert ledger_entry.running_balance == 18


def test_adjustment_increases_stock(client):
    response = client.post(
        "/api/v1/batches/B001/adjust",
        json={
            "quantity": 3,
            "reason": "Stock count correction",
            "actor_id": "STAFF-1"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["quantity_on_hand"] == "23.00"


def test_adjustment_requires_reason(client):
    response = client.post(
        "/api/v1/batches/B001/adjust",
        json={
            "quantity": -2,
            "actor_id": "STAFF-1"
        }
    )

    assert response.status_code == 400
    assert float(db.session.get(Batch, "B001").quantity_on_hand) == 20


def test_adjustment_cannot_make_stock_negative(client):
    response = client.post(
        "/api/v1/batches/B001/adjust",
        json={
            "quantity": -25,
            "reason": "Correction",
            "actor_id": "STAFF-1"
        }
    )

    assert response.status_code == 422
    assert float(db.session.get(Batch, "B001").quantity_on_hand) == 20