
import pytest

from app import create_app
from config import TestingConfig
from extensions import db
from models import Product, Batch, Movement
from stock.batches import StockManager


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


def create_product():
    product = Product(
        product_id="P999",
        name="Paracetamol",
        form="tablet",
        strength="500mg",
        standard_unit="tablet"
    )
    db.session.add(product)
    db.session.commit()


def test_receive_stock(client):
    create_product()

    response = client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    assert response.status_code == 201

    batch = Batch.query.first()
    assert batch is not None
    assert batch.quantity_on_hand == 100
    assert batch.status == "available"

    movement = Movement.query.first()
    assert movement is not None
    assert movement.type == "receive"


def test_receive_stock_for_unknown_product(client):
    response = client.post("/api/v1/receipts", json={
        "product_id": "UNKNOWN",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    assert response.status_code == 404



@pytest.mark.parametrize("quantity", [0, -5])
def test_receive_stock_rejects_invalid_quantity(client, quantity):
    create_product()

    response = client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": quantity,
        "location": "WARD-3"
    })

    assert response.status_code == 422



def test_view_batches(client):
    create_product()

    client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    response = client.get("/api/v1/batches")

    assert response.status_code == 200
    assert len(response.get_json()) == 1


def test_quarantine_batch(client):
    create_product()

    client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    batch = Batch.query.first()

    response = client.post(
        f"/api/v1/batches/{batch.batch_id}/quarantine"
    )

    assert response.status_code == 200
    assert db.session.get(Batch, batch.batch_id).status == "quarantined"


def test_adjust_batch(client):
    create_product()

    client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    batch = Batch.query.first()

    response = client.post(
        f"/api/v1/batches/{batch.batch_id}/adjust",
        json={
            "quantity": -10,
            "actor_id": "ST001",
            "reason": "Stock correction"
        }
    )

    assert response.status_code == 200
    assert db.session.get(Batch, batch.batch_id).quantity_on_hand == 90


def test_issue_stock(client):
    create_product()

    client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    batch = Batch.query.first()

    result = StockManager.issue_stock(
        batch.batch_id, 20, "ST001"
    )

    assert result["status_code"] == 200
    assert db.session.get(Batch, batch.batch_id).quantity_on_hand == 80


def test_stream_batches(client):
    create_product()

    client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    batches = list(StockManager.stream_batches())

    assert len(batches) == 1
    assert batches[0]["product_id"] == "P999"

def test_receive_stock_missing_fields(client):
    response = client.post("/api/v1/receipts", json={
        "product_id": "P999"
    })

    assert response.status_code == 400


def test_receive_stock_invalid_expiry(client):
    create_product()

    response = client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "invalid-date",
        "quantity": 100,
        "location": "WARD-3"
    })

    assert response.status_code == 422


def test_quarantine_unknown_batch(client):
    response = client.post("/api/v1/batches/UNKNOWN/quarantine")

    assert response.status_code == 404


def test_adjust_batch_negative_stock(client):
    create_product()

    client.post("/api/v1/receipts", json={
        "product_id": "P999",
        "lot_number": "LOT999",
        "expiry_date": "2027-12-31",
        "quantity": 100,
        "location": "WARD-3"
    })

    batch = Batch.query.first()

    response = client.post(
        f"/api/v1/batches/{batch.batch_id}/adjust",
        json={
            "quantity": -150,
            "actor_id": "ST001",
            "reason": "Stock correction"
        }
    )

    assert response.status_code == 422
