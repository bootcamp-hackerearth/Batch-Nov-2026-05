import pytest
from catalogue import (
    create_product,
    get_product,
    list_products,
    update_product,
    add_barcode,
    lookup_by_barcode,
)
from bedside import verify_and_administer


@pytest.fixture
def data():
    return {
        "products": [
            {
                "product_id": "P-PARA-500",
                "name": "Paracetamol",
                "form": "tablet",
                "strength": "500 mg",
                "barcodes": ["8901234567890", "HOSP-001"],
                "controlled_schedule": None,
                "standard_unit": "tablet",
            },
        ],
        "barcode_mappings": [
            {"barcode": "8901234567890", "product_id": "P-PARA-500", "symbology": "GTIN-14"},
            {"barcode": "HOSP-001", "product_id": "P-PARA-500", "symbology": "local"},
        ],
        "batches": [],
        "orders": [],
        "administrations": [],
    }


def test_create_product_success(data):
    res = create_product(
        data,
        product_id="P-AMOX-250",
        name="Amoxicillin",
        form="syrup",
        strength="250 mg/5 mL",
        standard_unit="mL",
    )
    assert res["status_code"] == 201
    assert res["result"] == "created"
    assert res["product"]["form"] == "syrup"
    assert res["product"]["controlled_schedule"] is None
    assert res["product"]["barcodes"] == []


def test_create_controlled_product_with_barcodes(data):
    res = create_product(
        data,
        product_id="P-MORPH-10",
        name="Morphine",
        form="injection",
        strength="10 mg/mL",
        standard_unit="ampoule",
        controlled_schedule="Schedule II",
        barcodes=[
            {"barcode": "08901112223334", "symbology": "GTIN-14"},
            "HOSP-MORPH-1",
        ],
    )
    assert res["status_code"] == 201
    assert res["product"]["controlled_schedule"] == "Schedule II"
    assert res["product"]["barcodes"] == ["08901112223334", "HOSP-MORPH-1"]
    assert len(data["barcode_mappings"]) == 4


def test_create_product_duplicate_id_returns_409(data):
    res = create_product(
        data,
        product_id="P-PARA-500",
        name="Paracetamol",
        form="tablet",
        strength="500 mg",
        standard_unit="tablet",
    )
    assert res["status_code"] == 409
    assert res["error"] == "duplicate product_id"


def test_create_product_invalid_form_returns_400(data):
    res = create_product(
        data,
        product_id="P-CAP-1",
        name="Test",
        form="capsule",
        strength="10 mg",
        standard_unit="capsule",
    )
    assert res["status_code"] == 400
    assert res["error"] == "invalid form"


def test_create_product_missing_required_field_returns_400(data):
    res = create_product(
        data,
        product_id="",
        name="Test",
        form="other",
        strength="10 mg",
        standard_unit="unit",
    )
    assert res["status_code"] == 400
    assert res["error"] == "invalid product_id"


def test_get_product_found_and_missing(data):
    ok = get_product(data, "P-PARA-500")
    assert ok["status_code"] == 200
    assert ok["product"]["name"] == "Paracetamol"

    missing = get_product(data, "P-404")
    assert missing["status_code"] == 404


def test_list_products_filters(data):
    create_product(
        data,
        product_id="P-MORPH-10",
        name="Morphine",
        form="injection",
        strength="10 mg/mL",
        standard_unit="ampoule",
        controlled_schedule="Schedule II",
    )
    assert len(list_products(data)["products"]) == 2
    assert len(list_products(data, form="injection")["products"]) == 1
    controlled = list_products(data, controlled_only=True)["products"]
    assert [p["product_id"] for p in controlled] == ["P-MORPH-10"]
    assert list_products(data, form="invalid")["status_code"] == 400


def test_update_product(data):
    res = update_product(
        data,
        "P-PARA-500",
        strength="650 mg",
        controlled_schedule="Schedule H",
    )
    assert res["status_code"] == 200
    assert res["product"]["strength"] == "650 mg"
    assert res["product"]["controlled_schedule"] == "Schedule H"

    assert update_product(data, "P-404", name="X")["status_code"] == 404
    assert update_product(data, "P-PARA-500", unknown_field="NEW")["status_code"] == 400
    assert update_product(data, "P-PARA-500", form="bad")["status_code"] == 400


def test_add_and_lookup_barcode(data):
    res = add_barcode(data, "P-PARA-500", "(01)08901234567890", symbology="GS1-128")
    assert res["status_code"] == 201
    assert res["mapping"]["symbology"] == "GS1-128"
    assert "(01)08901234567890" in data["products"][0]["barcodes"]

    lookup = lookup_by_barcode(data, "(01)08901234567890")
    assert lookup["status_code"] == 200
    assert lookup["product"]["product_id"] == "P-PARA-500"
    assert lookup["mapping"]["symbology"] == "GS1-128"


def test_add_barcode_validation_and_duplicates(data):
    assert add_barcode(data, "P-404", "ABC")["status_code"] == 404
    assert add_barcode(data, "P-PARA-500", "ABC", symbology="QR")["status_code"] == 400
    assert add_barcode(data, "P-PARA-500", "8901234567890")["status_code"] == 409
    assert lookup_by_barcode(data, "UNKNOWN")["status_code"] == 404


def test_integration_with_bedside_verification(data):
    create_product(
        data,
        product_id="P-IBU-400",
        name="Ibuprofen",
        form="tablet",
        strength="400 mg",
        standard_unit="tablet",
    )
    add_barcode(data, "P-IBU-400", "8909999999999", symbology="GTIN-14")
    data["batches"].append({
        "batch_id": "B-IBU-1",
        "product_id": "P-IBU-400",
        "lot_number": "L1",
        "expiry_date": "2027-12-31",
        "quantity_on_hand": 50,
        "location": "WARD-1",
        "status": "available",
    })
    data["orders"].append({
        "order_id": "ORD-10",
        "patient_id": "PAT-1",
        "product_id": "P-IBU-400",
        "dose": 400,
        "unit": "mg",
        "route": "oral",
        "scheduled_time": "2026-12-01T10:00:00",
        "status": "active",
    })

    res = verify_and_administer(
        data,
        order_id="ORD-10",
        scanned_patient_id="PAT-1",
        scanned_barcode="8909999999999",
        dose=400,
        route="oral",
        at="2026-12-01T10:05:00",
        batch_id="B-IBU-1",
    )
    assert res["status_code"] == 200
    assert res["result"] == "administered"
