from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
import pytest
from api.app import create_app
from models import Batch, MedicationOrder, Product, ProductBarcode

TZ = ZoneInfo("Asia/Kolkata")


@pytest.fixture
def client(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'test.db'}"
    app = create_app(database_url=db_url)
    db = app.config["DB_MANAGER"]
    now = datetime.now(TZ)

    with db.get_session() as session:
        session.add_all([
            Product(
                product_id="P001",
                name="Paracetamol",
                form="tablet",
                strength="500mg",
                controlled_schedule=None,
                standard_unit="tablet",
            ),
            Product(
                product_id="P005",
                name="Morphine",
                form="injection",
                strength="10mg",
                controlled_schedule="X",
                standard_unit="ml",
            ),
            ProductBarcode(barcode="8901001", product_id="P001", symbology="GTIN-14"),
            ProductBarcode(barcode="8901005", product_id="P005", symbology="GTIN-14"),
            MedicationOrder(
                order_id="ORD-1",
                patient_id="PAT-1",
                product_id="P001",
                dose=Decimal("500"),
                unit="mg",
                route="oral",
                scheduled_time=now,
                status="active",
            ),
            MedicationOrder(
                order_id="ORD-2",
                patient_id="PAT-2",
                product_id="P005",
                dose=Decimal("10"),
                unit="mg",
                route="IV",
                scheduled_time=now,
                status="active",
            ),
        ])
        session.commit()

    return app.test_client()


def test_receipts_creates_batch_and_rejects_past_expiry(client):
    future = (datetime.now(TZ).date() + timedelta(days=90)).isoformat()
    res = client.post("/api/v1/receipts", json={
        "product_id": "P001",
        "lot_number": "LOT-1",
        "expiry_date": future,
        "quantity": 50,
        "location": "PHARMACY",
    })
    assert res.status_code == 201
    assert "batch_id" in res.get_json()

    past = (datetime.now(TZ).date() - timedelta(days=1)).isoformat()
    bad = client.post("/api/v1/receipts", json={
        "product_id": "P001",
        "lot_number": "LOT-OLD",
        "expiry_date": past,
        "quantity": 10,
        "location": "PHARMACY",
    })
    assert bad.status_code == 422


def test_dispense_success_and_conflicts(client):
    future = (datetime.now(TZ).date() + timedelta(days=90)).isoformat()
    client.post("/api/v1/receipts", json={
        "product_id": "P001",
        "lot_number": "LOT-1",
        "expiry_date": future,
        "quantity": 10,
        "location": "PHARMACY",
    })

    ok = client.post("/api/v1/dispense", json={"order_id": "ORD-1", "quantity": 4})
    assert ok.status_code == 201
    body = ok.get_json()
    assert "batch_id" in body and "movement_id" in body

    no_stock = client.post("/api/v1/dispense", json={"order_id": "ORD-1", "quantity": 999})
    assert no_stock.status_code == 409

    bad_order = client.post("/api/v1/dispense", json={"order_id": "ORD-404", "quantity": 1})
    assert bad_order.status_code == 409


def test_bedside_verify_administered_and_blocked(client):
    mismatch = client.post("/api/v1/administrations/verify", json={
        "order_id": "ORD-1",
        "patient_wristband_id": "PAT-WRONG",
        "scanned_barcode": "8901001",
    })
    assert mismatch.status_code == 409
    assert mismatch.get_json()["block_reason"] == "patient mismatch"

    ok = client.post("/api/v1/administrations/verify", json={
        "order_id": "ORD-1",
        "patient_wristband_id": "PAT-1",
        "scanned_barcode": "8901001",
    })
    assert ok.status_code == 200
    assert ok.get_json()["result"] == "administered"


def test_controlled_handover_and_reconciliation(client):
    future = (datetime.now(TZ).date() + timedelta(days=90)).isoformat()
    client.post("/api/v1/receipts", json={
        "product_id": "P005",
        "lot_number": "MOR-1",
        "expiry_date": future,
        "quantity": 20,
        "location": "VAULT",
    })

    same_staff = client.post("/api/v1/controlled/handover", json={
        "location": "VAULT",
        "counts": [{"product_id": "P005", "counted": 18}],
        "staff_1": "S1",
        "staff_2": "S1",
    })
    assert same_staff.status_code == 422

    ok = client.post("/api/v1/controlled/handover", json={
        "location": "VAULT",
        "counts": [{"product_id": "P005", "counted": 18}],
        "staff_1": "S1",
        "staff_2": "S2",
    })
    assert ok.status_code == 200
    assert len(ok.get_json()["discrepancies"]) == 1

    today_str = datetime.now(TZ).date().isoformat()
    rec = client.get(f"/api/v1/reports/reconciliation?date={today_str}")
    assert rec.status_code == 200
    rows = rec.get_json()
    assert len(rows) == 1
    assert rows[0]["variance"] == -2.0


def test_quarantine_batch_and_empty_conflict(client):
    future = (datetime.now(TZ).date() + timedelta(days=90)).isoformat()
    rec = client.post("/api/v1/receipts", json={
        "product_id": "P001",
        "lot_number": "LOT-Q",
        "expiry_date": future,
        "quantity": 5,
        "location": "PHARMACY",
    })
    batch_id = rec.get_json()["batch_id"]

    # Deplete batch to empty
    client.post("/api/v1/dispense", json={"order_id": "ORD-1", "quantity": 5})
    empty_q = client.post(f"/api/v1/batches/{batch_id}/quarantine", json={"reason": "damaged"})
    assert empty_q.status_code == 409

    # Quarantine non-empty batch
    rec2 = client.post("/api/v1/receipts", json={
        "product_id": "P001",
        "lot_number": "LOT-Q2",
        "expiry_date": future,
        "quantity": 5,
        "location": "PHARMACY",
    })
    batch_id_2 = rec2.get_json()["batch_id"]
    ok_q = client.post(f"/api/v1/batches/{batch_id_2}/quarantine", json={"reason": "recall"})
    assert ok_q.status_code == 200
    assert ok_q.get_json()["status"] == "quarantined"
