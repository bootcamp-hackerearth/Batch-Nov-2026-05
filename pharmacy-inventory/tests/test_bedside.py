
import pytest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal
import bedside.verify as verify_module

from app import create_app
from config import TestingConfig
from extensions import db
from models import (
    Product,
    ProductBarcode,
    Batch,
    MedicationOrder,
    Movement,
    Administration,
)
from bedside import BedsideVerifier


@pytest.fixture
def client():
    app = create_app(TestingConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()

        now = datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)

        product = Product(
            product_id="P1",
            name="Paracetamol",
            form="tablet",
            strength="500 mg",
            standard_unit="tablet",
            controlled_schedule=None
        )

        db.session.add(product)
        db.session.add_all([
            ProductBarcode(
                barcode="8901234567890",
                product_id="P1",
                symbology="GTIN-14"
            ),
            ProductBarcode(
                barcode="HOSP-001",
                product_id="P1",
                symbology="local"
            )
        ])

        batch = Batch(
            batch_id="B1",
            product_id="P1",
            lot_number="A12",
            expiry_date=now.date() + timedelta(days=180),
            quantity_on_hand=Decimal("100"),
            location="WARD-3",
            status="available"
        )

        order = MedicationOrder(
            order_id="ORD-1",
            patient_id="PAT-1",
            product_id="P1",
            dose=Decimal("500"),
            unit="mg",
            route="oral",
            scheduled_time=now,
            status="active"
        )

        db.session.add_all([batch, order])
        db.session.commit()

        dispense = Movement(
            movement_id="M1",
            batch_id="B1",
            type="dispense",
            quantity=Decimal("-10"),
            order_id="ORD-1",
            actor_id="STAFF-1"
        )

        db.session.add(dispense)
        db.session.commit()

        with app.test_client() as test_client:
            yield test_client

        db.session.remove()
        db.drop_all()


def give(client, **changes):
    data = {
        "order_id": "ORD-1",
        "patient_wristband_id": "PAT-1",
        "scanned_barcode": "8901234567890",
        "dose": 500,
        "route": "oral",
        "actor_id": "STAFF-1",
        "batch_id": "B1"
    }
    data.update(changes)

    response = client.post(
        "/api/v1/administrations/verify",
        json=data
    )
    return response, response.get_json()


def test_all_match_is_administered(client):
    response, result = give(client)
    assert response.status_code == 200
    assert result["result"] == "administered"


def test_hospital_barcode_also_works(client):
    response, result = give(client, scanned_barcode="HOSP-001")
    assert response.status_code == 200
    assert result["result"] == "administered"


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"patient_wristband_id": "PAT-2"}, "patient mismatch"),
        ({"scanned_barcode": "0000000000000"}, "unknown product"),
        ({"dose": 250}, "dose mismatch"),
        ({"dose": 500.01}, "dose mismatch"),
        ({"route": "IV"}, "route mismatch"),
        ({"batch_id": "UNKNOWN"}, "no valid dispensed batch"),
    ]
)
def test_verification_mismatches_block(client, changes, reason):
    response, result = give(client, **changes)
    assert response.status_code == 409
    assert result["block_reason"] == reason


def test_product_mismatch_blocks(client):
    with client.application.app_context():
        product = Product(
            product_id="P2",
            name="Ibuprofen",
            form="tablet",
            strength="400 mg",
            standard_unit="tablet"
        )
        db.session.add(product)
        db.session.add(ProductBarcode(
            barcode="OTHER-001",
            product_id="P2",
            symbology="local"
        ))
        db.session.commit()

    response, result = give(client, scanned_barcode="OTHER-001")
    assert response.status_code == 409
    assert result["block_reason"] == "product mismatch"


def test_outside_time_window_blocks(client):
    with client.application.app_context():
        order = db.session.get(MedicationOrder, "ORD-1")
        order.scheduled_time = (
            datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)
            - timedelta(minutes=90)
        )
        db.session.commit()

    response, result = give(client)
    assert response.status_code == 409
    assert result["block_reason"] == "outside window"


def test_exactly_60_minutes_late_is_allowed(client, monkeypatch):
    fixed_now = datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None,microsecond=0)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz:
                return fixed_now.replace(tzinfo=tz)
            return fixed_now

    monkeypatch.setattr(verify_module, "datetime", FrozenDateTime)

    with client.application.app_context():
        order = db.session.get(MedicationOrder, "ORD-1")
        order.scheduled_time = fixed_now - timedelta(minutes=60)
        db.session.commit()

    response, result = give(client)
    # print("DEBUG RESULT:", result)

    assert response.status_code == 200
    assert result["result"] == "administered"



def test_cancelled_order_blocks(client):
    with client.application.app_context():
        order = db.session.get(MedicationOrder, "ORD-1")
        order.status = "cancelled"
        db.session.commit()

    response, result = give(client)
    assert response.status_code == 409
    assert result["block_reason"] == "order not active"


def test_quarantined_batch_blocks(client):
    with client.application.app_context():
        batch = db.session.get(Batch, "B1")
        batch.status = "quarantined"
        db.session.commit()

    response, result = give(client)
    assert response.status_code == 409
    assert result["block_reason"] == "batch quarantined"


def test_blocked_attempt_is_logged(client):
    response, result = give(client, patient_wristband_id="PAT-2")

    with client.application.app_context():
        records = Administration.query.all()
        assert len(records) == 1
        assert records[0].result == "blocked"
        assert records[0].block_reason == "patient mismatch"


def test_successful_administration_completes_order(client):
    response, result = give(client)

    with client.application.app_context():
        order = db.session.get(MedicationOrder, "ORD-1")
        assert order.status == "completed"

        record = Administration.query.one()
        assert record.result == "administered"


def test_no_override_parameter_exists():
    with pytest.raises(TypeError):
        BedsideVerifier.verify_and_administer(
            order_id="ORD-1",
            patient_id="PAT-2",
            barcode="8901234567890",
            dose=Decimal("500"),
            route="oral",
            actor_id="STAFF-1",
            override=True
        )
