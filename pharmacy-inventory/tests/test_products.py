import pytest

from app import create_app
from config import TestingConfig
from extensions import db
from models import Product, ProductBarcode, Batch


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


def product_data():
    return {
        "product_id": "P999",
        "name": "Paracetamol",
        "form": "tablet",
        "strength": "500mg",
        "controlled_schedule": None,
        "standard_unit": "tablet",
        "barcodes": [
            {
                "barcode": "TEST999",
                "symbology": "local"
            }
        ]
    }


def test_create_product(client):
    response = client.post(
        "/api/v1/products",
        json=product_data()
    )

    assert response.status_code == 201
    assert response.get_json()["product_id"] == "P999"

    assert db.session.get(Product, "P999") is not None
    assert db.session.get(ProductBarcode, "TEST999") is not None


def test_get_all_products(client):
    client.post("/api/v1/products", json=product_data())

    response = client.get("/api/v1/products")

    assert response.status_code == 200
    assert len(response.get_json()) == 1


def test_get_product_by_id(client):
    client.post("/api/v1/products", json=product_data())

    response = client.get("/api/v1/products/P999")

    assert response.status_code == 200
    assert response.get_json()["name"] == "Paracetamol"


def test_update_product(client):
    client.post("/api/v1/products", json=product_data())

    response = client.put(
        "/api/v1/products/P999",
        json={
            "name": "Updated Paracetamol",
            "strength": "650mg"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["name"] == "Updated Paracetamol"
    assert response.get_json()["strength"] == "650mg"


def test_delete_product(client):
    client.post("/api/v1/products", json=product_data())

    response = client.delete("/api/v1/products/P999")

    assert response.status_code == 200
    assert db.session.get(Product, "P999") is None


def test_get_deleted_product_returns_404(client):
    response = client.get("/api/v1/products/UNKNOWN")

    assert response.status_code == 404


def test_duplicate_product_returns_409(client):
    client.post("/api/v1/products", json=product_data())

    response = client.post(
        "/api/v1/products",
        json=product_data()
    )

    assert response.status_code == 409


def test_product_with_invalid_form_returns_400(client):
    data = product_data()
    data["form"] = "invalid"

    response = client.post("/api/v1/products", json=data)

    assert response.status_code == 400


def test_product_with_existing_batch_cannot_be_deleted(client):
    client.post("/api/v1/products", json=product_data())

    batch = Batch(
        batch_id="B999",
        product_id="P999",
        lot_number="LOT999",
        expiry_date="2027-12-31",
        quantity_on_hand=10,
        location="WARD-3",
        status="available"
    )

    db.session.add(batch)
    db.session.commit()

    response = client.delete("/api/v1/products/P999")

    assert response.status_code == 409
    assert db.session.get(Product, "P999") is not None

def test_missing_fields_returns_specific_error(client):
    data = product_data()
    data.pop("name")
    data.pop("strength")

    response = client.post("/api/v1/products", json=data)

    assert response.status_code == 400
    assert response.get_json()["error"] == "Required fields missing: name, strength"


def test_invalid_barcode_symbology_returns_specific_error(client):
    data = product_data()
    data["barcodes"][0]["symbology"] = "INVALID"

    response = client.post("/api/v1/products", json=data)

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid barcode symbology"


def test_empty_product_name_update_returns_specific_error(client):
    client.post("/api/v1/products", json=product_data())

    response = client.put(
        "/api/v1/products/P999",
        json={"name": ""}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "name cannot be empty"


def test_invalid_update_field_returns_specific_error(client):
    client.post("/api/v1/products", json=product_data())

    response = client.put(
        "/api/v1/products/P999",
        json={"price": 500}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid fields: price"