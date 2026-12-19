
import pytest
from datetime import date, datetime, timedelta

from app import create_app
from config import TestingConfig
from extensions import db
from models import Product, ControlledHandover, DiscrepancyCase
from reports.reconciliation import ReconciliationManager


@pytest.fixture
def app_context():
    app = create_app(TestingConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()

        db.session.add(Product(
            product_id="P-MORPH",
            name="Morphine",
            form="injection",
            strength="10mg",
            standard_unit="ampoule",
            controlled_schedule="X"
        ))
        db.session.commit()

        yield

        db.session.remove()
        db.drop_all()


def test_report_contains_handover_and_discrepancy(app_context):
    today = date.today()
    now = datetime.combine(today, datetime.min.time()) + timedelta(hours=10)

    db.session.add(ControlledHandover(
        handover_id="H001",
        product_id="P-MORPH",
        location="WARD-3",
        staff_1="ST001",
        staff_2="ST002",
        expected=20,
        counted=18,
        variance=-2,
        at=now
    ))

    db.session.add(DiscrepancyCase(
        case_id="D001",
        product_id="P-MORPH",
        location="WARD-3",
        expected=20,
        counted=18,
        status="open",
        opened_at=now
    ))
    db.session.commit()

    result = ReconciliationManager().generate_report(today)

    assert result["total_records"] == 1
    assert result["total_discrepancies"] == 1
    assert result["report"][0]["product_id"] == "P-MORPH"
    assert result["report"][0]["variance"] == "-2.00"
    assert result["discrepancies"][0]["case_id"] == "D001"


def test_matching_handover_has_zero_variance(app_context):
    today = date.today()

    db.session.add(ControlledHandover(
        handover_id="H002",
        product_id="P-MORPH",
        location="WARD-3",
        staff_1="ST001",
        staff_2="ST002",
        expected=20,
        counted=20,
        variance=0,
        at=datetime.combine(today, datetime.min.time())
    ))
    db.session.commit()

    result = ReconciliationManager().generate_report(today)

    assert result["total_records"] == 1
    assert result["report"][0]["variance"] == "0.00"
    assert result["total_discrepancies"] == 0


def test_report_does_not_include_other_dates(app_context):
    today = date.today()
    yesterday = today - timedelta(days=1)

    db.session.add(ControlledHandover(
        handover_id="H003",
        product_id="P-MORPH",
        location="WARD-3",
        staff_1="ST001",
        staff_2="ST002",
        expected=20,
        counted=18,
        variance=-2,
        at=datetime.combine(yesterday, datetime.min.time())
    ))
    db.session.commit()

    result = ReconciliationManager().generate_report(today)

    assert result["total_records"] == 0
    assert result["total_discrepancies"] == 0
    assert result["report"] == []
    assert result["discrepancies"] == []
