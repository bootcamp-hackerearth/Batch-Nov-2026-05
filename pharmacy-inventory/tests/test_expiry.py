
import pytest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app import create_app
from config import TestingConfig
from extensions import db
from models import Product, Batch
from expiry import (
    EXPIRY_JOB_TIME,
    NEAR_EXPIRY_DAYS,
    TIMEZONE,
    run_database_expiry_job,
    get_near_expiry_warnings,
)


@pytest.fixture
def client():
    app = create_app(TestingConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()

        today = datetime.now(ZoneInfo(TIMEZONE)).date()

        product = Product(
            product_id="P1",
            name="Paracetamol",
            form="tablet",
            strength="500 mg",
            standard_unit="tablet"
        )
        db.session.add(product)

        batches = [
            Batch(
                batch_id="B-EXPIRED",
                product_id="P1",
                lot_number="L1",
                expiry_date=today - timedelta(days=1),
                quantity_on_hand=20,
                location="WARD-1",
                status="available"
            ),
            Batch(
                batch_id="B-TODAY",
                product_id="P1",
                lot_number="L2",
                expiry_date=today,
                quantity_on_hand=15,
                location="WARD-1",
                status="available"
            ),
            Batch(
                batch_id="B-NEAR-10",
                product_id="P1",
                lot_number="L3",
                expiry_date=today + timedelta(days=10),
                quantity_on_hand=30,
                location="WARD-1",
                status="available"
            ),
            Batch(
                batch_id="B-NEAR-30",
                product_id="P1",
                lot_number="L4",
                expiry_date=today + timedelta(days=30),
                quantity_on_hand=40,
                location="WARD-1",
                status="available"
            ),
            Batch(
                batch_id="B-OK-31",
                product_id="P1",
                lot_number="L5",
                expiry_date=today + timedelta(days=31),
                quantity_on_hand=100,
                location="WARD-1",
                status="available"
            ),
            Batch(
                batch_id="B-EMPTY",
                product_id="P1",
                lot_number="L6",
                expiry_date=today - timedelta(days=10),
                quantity_on_hand=0,
                location="WARD-1",
                status="empty"
            )
        ]

        db.session.add_all(batches)
        db.session.commit()

        with app.test_client() as test_client:
            yield test_client

        db.session.remove()
        db.drop_all()


def test_default_configuration():
    assert NEAR_EXPIRY_DAYS == 30
    assert EXPIRY_JOB_TIME == "00:15"
    assert TIMEZONE == "Asia/Kolkata"


def test_expiry_job_quarantines_and_flags_batches(client):
    with client.application.app_context():
        today = datetime.now(ZoneInfo(TIMEZONE)).date()

        result = run_database_expiry_job(today=today)

        assert result["status_code"] == 200
        assert result["result"] == "completed"
        assert result["quarantined"] == ["B-EXPIRED", "B-TODAY"]
        assert result["near_expiry"] == ["B-NEAR-10", "B-NEAR-30"]
        assert len(result["warnings"]) == 2

        assert result["warnings"][0]["days_remaining"] == 10
        assert result["warnings"][1]["days_remaining"] == 30

        assert db.session.get(Batch, "B-EXPIRED").status == "quarantined"
        assert db.session.get(Batch, "B-TODAY").status == "quarantined"
        assert db.session.get(Batch, "B-NEAR-10").status == "near_expiry"
        assert db.session.get(Batch, "B-NEAR-30").status == "near_expiry"
        assert db.session.get(Batch, "B-OK-31").status == "available"
        assert db.session.get(Batch, "B-EMPTY").status == "empty"


def test_near_expiry_batch_eventually_quarantined(client):
    with client.application.app_context():
        today = datetime.now(ZoneInfo(TIMEZONE)).date()

        run_database_expiry_job(today=today)
        result = run_database_expiry_job(
            today=today + timedelta(days=10)
        )

        assert "B-NEAR-10" in result["quarantined"]
        assert db.session.get(Batch, "B-NEAR-10").status == "quarantined"


def test_near_expiry_warnings_do_not_change_status(client):
    with client.application.app_context():
        today = datetime.now(ZoneInfo(TIMEZONE)).date()

        warnings = get_near_expiry_warnings(today=today)

        assert [w["batch_id"] for w in warnings] == [
            "B-NEAR-10", "B-NEAR-30"
        ]

        assert db.session.get(Batch, "B-NEAR-10").status == "available"


def test_invalid_near_expiry_days(client):
    with client.application.app_context():
        result = run_database_expiry_job(near_expiry_days=-1)
        assert result["status_code"] == 400


def test_quarantined_and_empty_batches_remain_unchanged(client):
    with client.application.app_context():
        today = datetime.now(ZoneInfo(TIMEZONE)).date()

        batch = db.session.get(Batch, "B-EMPTY")
        batch.status = "empty"

        quarantined = db.session.get(Batch, "B-EXPIRED")
        quarantined.status = "quarantined"

        db.session.commit()

        run_database_expiry_job(today=today)

        assert batch.status == "empty"
        assert quarantined.status == "quarantined"
