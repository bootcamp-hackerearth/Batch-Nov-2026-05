
import pytest

from app import create_app
from config import TestingConfig
from extensions import db
from models import Product, ProductBarcode, Batch
from catalogue import ProductMaster


@pytest.fixture
def app_context():
    app = create_app(TestingConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()
        yield
        db.session.remove()
        db.drop_all()


def product_data(product_id="P-PARA-500"):
    return {
        "product_id": product_id,
        "name": "Paracetamol",
        "form": "tablet",
        "strength": "500 mg",
        "standard_unit": "tablet",
        "controlled_schedule": None,
        "barcodes": [
            {"barcode": f"BC-{product_id}", "symbology": "local"}
        ],
    }


def test_create_product_success(app_context):
    result = ProductMaster.create_product(
        product_data("P-AMOX-250")
    )

    assert result["status_code"] == 201
    assert result["result"] == "created"
    assert db.session.get(Product, "P-AMOX-250") is not None


def test_create_controlled_product_with_barcodes(app_context):
    data = product_data("P-MORPH-10")
    data.update({
        "name": "Morphine",
        "form": "injection",
        "strength": "10 mg/mL",
        "standard_unit": "ampoule",
        "controlled_schedule": "X",
        "barcodes": [
            {"barcode": "MORPH-001", "symbology": "GTIN-14"},
            {"barcode": "MORPH-HOSP", "symbology": "local"},
        ],
    })

    result = ProductMaster.create_product(data)

    assert result["status_code"] == 201
    assert result["product"].controlled_schedule == "X"
    assert len(result["product"].barcodes) == 2


def test_create_duplicate_product_returns_409(app_context):
    data = product_data()
    ProductMaster.create_product(data)

    result = ProductMaster.create_product(data)

    assert result["status_code"] == 409


def test_create_invalid_form_returns_400(app_context):
    data = product_data()
    data["form"] = "capsule"

    result = ProductMaster.create_product(data)

    assert result["status_code"] == 400


def test_create_missing_required_field_returns_400(app_context):
    data = product_data()
    data["product_id"] = ""

    result = ProductMaster.create_product(data)

    assert result["status_code"] == 400


def test_get_product_found_and_missing(app_context):
    ProductMaster.create_product(product_data())

    result = ProductMaster.get_product("P-PARA-500")
    missing = ProductMaster.get_product("P-404")

    assert result["status_code"] == 200
    assert result["product"].name == "Paracetamol"
    assert missing["status_code"] == 404


def test_list_products_filters(app_context):
    ProductMaster.create_product(product_data())

    controlled = product_data("P-MORPH-10")
    controlled.update({
        "name": "Morphine",
        "form": "injection",
        "controlled_schedule": "X",
    })
    ProductMaster.create_product(controlled)

    assert len(ProductMaster.list_products()["products"]) == 2
    assert len(ProductMaster.list_products(form="injection")["products"]) == 1

    result = ProductMaster.list_products(controlled_only=True)
    assert [p.product_id for p in result["products"]] == ["P-MORPH-10"]

    assert ProductMaster.list_products(form="invalid")["status_code"] == 400


def test_update_product(app_context):
    ProductMaster.create_product(product_data())

    result = ProductMaster.update_product(
        "P-PARA-500",
        {"strength": "650 mg", "controlled_schedule": "H"}
    )

    assert result["status_code"] == 200
    assert result["product"].strength == "650 mg"
    assert result["product"].controlled_schedule == "H"

    assert ProductMaster.update_product(
        "P-404", {"name": "X"}
    )["status_code"] == 404

    assert ProductMaster.update_product(
        "P-PARA-500", {"unknown_field": "NEW"}
    )["status_code"] == 400

    assert ProductMaster.update_product(
        "P-PARA-500", {"form": "bad"}
    )["status_code"] == 400


def test_add_and_lookup_barcode(app_context):
    ProductMaster.create_product(product_data())

    result = ProductMaster.add_barcode(
        "P-PARA-500",
        "NEW-BC",
        symbology="GS1-128"
    )

    assert result["status_code"] == 201
    assert result["mapping"].symbology == "GS1-128"

    lookup = ProductMaster.lookup_by_barcode("NEW-BC")

    assert lookup["status_code"] == 200
    assert lookup["product"].product_id == "P-PARA-500"


def test_barcode_validation_and_duplicates(app_context):
    ProductMaster.create_product(product_data())

    assert ProductMaster.add_barcode(
        "P-404", "ABC"
    )["status_code"] == 404

    assert ProductMaster.add_barcode(
        "P-PARA-500", "ABC", symbology="QR"
    )["status_code"] == 400

    assert ProductMaster.add_barcode(
        "P-PARA-500", "BC-P-PARA-500"
    )["status_code"] == 409

    assert ProductMaster.lookup_by_barcode(
        "UNKNOWN"
    )["status_code"] == 404


def test_update_product_barcodes(app_context):
    ProductMaster.create_product(product_data())

    result = ProductMaster.update_product(
        "P-PARA-500",
        {
            "barcodes": [
                {"barcode": "NEW-BC", "symbology": "local"}
            ]
        }
    )

    assert result["status_code"] == 200
    assert db.session.get(ProductBarcode, "NEW-BC") is not None
    assert db.session.get(ProductBarcode, "BC-P-PARA-500") is None


def test_delete_product(app_context):
    ProductMaster.create_product(product_data())

    result = ProductMaster.delete_product("P-PARA-500")

    assert result["status_code"] == 200
    assert db.session.get(Product, "P-PARA-500") is None


def test_product_with_batch_cannot_be_deleted(app_context):
    ProductMaster.create_product(product_data())

    db.session.add(Batch(
        batch_id="B999",
        product_id="P-PARA-500",
        lot_number="LOT999",
        expiry_date="2027-12-31",
        quantity_on_hand=10,
        location="WARD-3",
        status="available"
    ))
    db.session.commit()

    result = ProductMaster.delete_product("P-PARA-500")

    assert result["status_code"] == 409
    assert db.session.get(Product, "P-PARA-500") is not None
