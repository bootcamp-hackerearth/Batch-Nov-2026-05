import uuid
import pytest

from api.app import create_app
from models import Batch, Product
from storage import build_sample_data


@pytest.fixture
def client():
    data = build_sample_data()
    app = create_app(data=data)
    app.config["TESTING"] = True
    return app.test_client()


def test_models_round_trip():
    prod = Product(
        product_id="P001",
        name="Paracetamol",
        form="tablet",
        strength="500mg",
        standard_unit="tablet",
    )
    raw = prod.to_dict()
    assert Product.from_dict(raw) == prod

    batch = Batch(
        product_id="P001",
        lot_number="L1",
        expiry_date="2027-06-30",
        quantity_on_hand=50,
        location="PHARMACY",
    )
    assert uuid.UUID(batch.batch_id)


def test_post_receipt_returns_201_with_uuid_batch_id(client):
    res = client.post(
        "/api/v1/receipts",
        json={
            "product_id": "P001",
            "lot_number": "LOT-API-1",
            "expiry_date": "2027-12-31",
            "quantity": 25,
            "location": "PHARMACY",
        },
    )
    assert res.status_code == 201
    body = res.get_json()
    assert "batch_id" in body
    assert uuid.UUID(body["batch_id"])


def test_post_receipt_past_expiry_returns_422(client):
    res = client.post(
        "/api/v1/receipts",
        json={
            "product_id": "P001",
            "lot_number": "LOT-OLD",
            "expiry_date": "2020-01-01",
            "quantity": 10,
            "location": "PHARMACY",
        },
    )
    assert res.status_code == 422
    assert res.get_json()["error"] == "expiry in the past"


def test_post_dispense_returns_201(client):
    res = client.post(
        "/api/v1/dispense",
        json={"order_id": "ORD-001", "quantity": 5},
    )
    assert res.status_code == 201
    body = res.get_json()
    assert "batch_id" in body
    assert "movement_id" in body


def test_post_dispense_inactive_order_returns_409(client):
    res = client.post(
        "/api/v1/dispense",
        json={"order_id": "ORD-404", "quantity": 5},
    )
    assert res.status_code == 409
    assert res.get_json()["error"] == "order not active"


def test_post_dispense_no_available_batch_returns_409(client):
    res = client.post(
        "/api/v1/dispense",
        json={"order_id": "ORD-001", "quantity": 99999},
    )
    assert res.status_code == 409
    assert res.get_json()["error"] == "no available batch"
