import pytest
from bedside import verify_and_administer


@pytest.fixture
def data():
    return {
        "products": [
            {"product_id": "P-PARA-500", "name": "Paracetamol", "form": "tablet",
             "strength": "500 mg", "barcodes": ["8901234567890", "HOSP-001"],
             "controlled_schedule": None, "standard_unit": "tablet"},
            {"product_id": "P-IBU-400", "name": "Ibuprofen", "form": "tablet",
             "strength": "400 mg", "barcodes": ["8909999999999"],
             "controlled_schedule": None, "standard_unit": "tablet"},
        ],
        "batches": [
            {"batch_id": "B1", "product_id": "P-PARA-500", "lot_number": "A12",
             "expiry_date": "2027-06-30", "quantity_on_hand": 100,
             "location": "WARD-3", "status": "available"},
            {"batch_id": "B2", "product_id": "P-PARA-500", "lot_number": "A01",
             "expiry_date": "2026-11-30", "quantity_on_hand": 10,
             "location": "WARD-3", "status": "quarantined"},
        ],
        "orders": [
            {"order_id": "ORD-1", "patient_id": "PAT-1", "product_id": "P-PARA-500",
             "dose": 500, "unit": "mg", "route": "oral",
             "scheduled_time": "2026-12-01T10:00:00", "status": "active"},
            {"order_id": "ORD-2", "patient_id": "PAT-1", "product_id": "P-PARA-500",
             "dose": 500, "unit": "mg", "route": "oral",
             "scheduled_time": "2026-12-01T10:00:00", "status": "cancelled"},
        ],
        "administrations": [],
    }


def give(data, **changes):
    """A correct administration; override any field to make it wrong."""
    args = dict(order_id="ORD-1", scanned_patient_id="PAT-1",
                scanned_barcode="8901234567890", dose=500, route="oral",
                at="2026-12-01T10:15:00", batch_id="B1")
    args.update(changes)
    return verify_and_administer(data, **args)


def test_all_match_is_administered(data):
    res = give(data)
    assert res["status_code"] == 200
    assert res["result"] == "administered"


def test_hospital_barcode_also_works(data):
    assert give(data, scanned_barcode="HOSP-001")["result"] == "administered"


def test_T01_patient_mismatch_blocks(data):
    res = give(data, scanned_patient_id="PAT-2")
    assert res["status_code"] == 409
    assert res["block_reason"] == "patient mismatch"
    assert data["administrations"][-1]["result"] == "blocked"


def test_product_mismatch_blocks(data):
    assert give(data, scanned_barcode="8909999999999")["block_reason"] == "product mismatch"


def test_dose_mismatch_blocks(data):
    assert give(data, dose=250)["block_reason"] == "dose mismatch"


def test_dose_tolerance_is_zero(data):
    assert give(data, dose=500.01)["block_reason"] == "dose mismatch"


def test_route_mismatch_blocks(data):
    assert give(data, route="IV")["block_reason"] == "route mismatch"


def test_T06_90_minutes_late_blocks(data):
    assert give(data, at="2026-12-01T11:30:00")["block_reason"] == "outside window"


def test_90_minutes_early_blocks(data):
    assert give(data, at="2026-12-01T08:30:00")["block_reason"] == "outside window"


def test_exactly_60_minutes_late_is_allowed(data):
    assert give(data, at="2026-12-01T11:00:00")["result"] == "administered"


def test_T08_unknown_barcode_blocks(data):
    res = give(data, scanned_barcode="0000000000000")
    assert res["status_code"] == 409
    assert res["block_reason"] == "unknown product"


def test_cancelled_order_blocks(data):
    assert give(data, order_id="ORD-2")["block_reason"] == "order not active"


def test_missing_order_blocks(data):
    assert give(data, order_id="ORD-404")["block_reason"] == "order not active"


def test_quarantined_batch_blocks(data):
    assert give(data, batch_id="B2")["block_reason"] == "batch not usable"


def test_every_attempt_is_logged(data):
    patient_order = data["orders"][0].copy()
    patient_order["order_id"] = "ORD-PATIENT"
    data["orders"].append(patient_order)

    route_order = data["orders"][0].copy()
    route_order["order_id"] = "ORD-ROUTE"
    data["orders"].append(route_order)

    give(data)
    give(data, order_id="ORD-PATIENT", scanned_patient_id="PAT-2")
    give(data, order_id="ORD-ROUTE", route="IV")

    logged = data["administrations"]

    assert [a["result"] for a in logged] == ["administered", "blocked", "blocked"]
    assert logged[1]["block_reason"] == "patient mismatch"
    assert logged[2]["block_reason"] == "route mismatch"


def test_no_override_parameter_exists(data):
    with pytest.raises(TypeError):
        give(data, scanned_patient_id="PAT-2", override=True)
