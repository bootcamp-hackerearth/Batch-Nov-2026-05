import pytest
from expiry.job import (
    EXPIRY_JOB_TIME,
    NEAR_EXPIRY_DAYS,
    TIMEZONE,
    get_near_expiry_warnings,
    run_expiry_job,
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
                "barcodes": ["8901234567890"],
                "controlled_schedule": None,
                "standard_unit": "tablet",
            },
        ],
        "batches": [
            {
                "batch_id": "B-EXPIRED-PAST",
                "product_id": "P-PARA-500",
                "lot_number": "L1",
                "expiry_date": "2026-11-30",
                "quantity_on_hand": 20,
                "location": "WARD-1",
                "status": "available",
            },
            {
                "batch_id": "B-EXPIRES-TODAY",
                "product_id": "P-PARA-500",
                "lot_number": "L2",
                "expiry_date": "2026-12-01",
                "quantity_on_hand": 15,
                "location": "WARD-1",
                "status": "available",
            },
            {
                "batch_id": "B-NEAR-10",
                "product_id": "P-PARA-500",
                "lot_number": "L3",
                "expiry_date": "2026-12-11",
                "quantity_on_hand": 30,
                "location": "WARD-1",
                "status": "available",
            },
            {
                "batch_id": "B-NEAR-30",
                "product_id": "P-PARA-500",
                "lot_number": "L4",
                "expiry_date": "2026-12-31",
                "quantity_on_hand": 40,
                "location": "WARD-1",
                "status": "available",
            },
            {
                "batch_id": "B-OK-31",
                "product_id": "P-PARA-500",
                "lot_number": "L5",
                "expiry_date": "2027-01-01",
                "quantity_on_hand": 100,
                "location": "WARD-1",
                "status": "available",
            },
            {
                "batch_id": "B-EMPTY",
                "product_id": "P-PARA-500",
                "lot_number": "L6",
                "expiry_date": "2026-11-01",
                "quantity_on_hand": 0,
                "location": "WARD-1",
                "status": "empty",
            },
        ],
        "orders": [
            {
                "order_id": "ORD-1",
                "patient_id": "PAT-1",
                "product_id": "P-PARA-500",
                "dose": 500,
                "unit": "mg",
                "route": "oral",
                "scheduled_time": "2026-12-01T10:00:00",
                "status": "active",
            },
        ],
        "administrations": [],
    }


def test_default_configuration():
    assert NEAR_EXPIRY_DAYS == 30
    assert EXPIRY_JOB_TIME == "00:15"
    assert TIMEZONE == "Asia/Kolkata"


def test_run_expiry_job_quarantines_and_flags_near_expiry(data):
    res = run_expiry_job(data, today="2026-12-01")

    assert res["status_code"] == 200
    assert res["result"] == "completed"
    assert res["run_date"] == "2026-12-01"
    assert res["quarantined"] == ["B-EXPIRED-PAST", "B-EXPIRES-TODAY"]
    assert res["near_expiry"] == ["B-NEAR-10", "B-NEAR-30"]
    assert len(res["warnings"]) == 2
    assert res["warnings"][0]["days_remaining"] == 10
    assert res["warnings"][1]["days_remaining"] == 30

    statuses = {b["batch_id"]: b["status"] for b in data["batches"]}
    assert statuses["B-EXPIRED-PAST"] == "quarantined"
    assert statuses["B-EXPIRES-TODAY"] == "quarantined"
    assert statuses["B-NEAR-10"] == "near_expiry"
    assert statuses["B-NEAR-30"] == "near_expiry"
    assert statuses["B-OK-31"] == "available"
    assert statuses["B-EMPTY"] == "empty"


def test_near_expiry_eventually_quarantines_on_expiry_date(data):
    run_expiry_job(data, today="2026-12-01")
    res = run_expiry_job(data, today="2026-12-11")

    assert "B-NEAR-10" in res["quarantined"]
    batch = next(b for b in data["batches"] if b["batch_id"] == "B-NEAR-10")
    assert batch["status"] == "quarantined"


def test_get_near_expiry_warnings_does_not_mutate(data):
    warnings = get_near_expiry_warnings(data, today="2026-12-01")
    assert [w["batch_id"] for w in warnings] == ["B-NEAR-10", "B-NEAR-30"]
    statuses = {b["batch_id"]: b["status"] for b in data["batches"]}
    assert statuses["B-NEAR-10"] == "available"


def test_invalid_near_expiry_days_returns_400(data):
    res = run_expiry_job(data, today="2026-12-01", near_expiry_days=-1)
    assert res["status_code"] == 400


def test_integration_with_bedside_R03_and_R07(data):
    run_expiry_job(data, today="2026-12-01")

    # R-03: quarantined batch is blocked at bedside
    blocked = verify_and_administer(
        data,
        order_id="ORD-1",
        scanned_patient_id="PAT-1",
        scanned_barcode="8901234567890",
        dose=500,
        route="oral",
        at="2026-12-01T10:05:00",
        batch_id="B-EXPIRES-TODAY",
    )
    assert blocked["status_code"] == 409
    assert blocked["block_reason"] == "batch not usable"

    # R-07: near_expiry batch remains usable until expired or quarantined
    allowed = verify_and_administer(
        data,
        order_id="ORD-1",
        scanned_patient_id="PAT-1",
        scanned_barcode="8901234567890",
        dose=500,
        route="oral",
        at="2026-12-01T10:05:00",
        batch_id="B-NEAR-10",
    )
    assert allowed["status_code"] == 200
    assert allowed["result"] == "administered"
