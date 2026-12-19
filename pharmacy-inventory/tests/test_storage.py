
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


def create_stock():
    product = Product(
        product_id="P999",
        name="Paracetamol",
        form="tablet",
        strength="500mg",
        standard_unit="tablet"
    )
    db.session.add(product)
    db.session.commit()

    return StockManager.receive_stock(
        "P999",
        "LOT999",
        "2027-12-31",
        100,
        "WARD-3"
    )


def test_received_stock_is_saved_in_database(client):
    result = create_stock()

    assert result["status_code"] == 201
    assert Batch.query.count() == 1
    assert Movement.query.count() == 1


def test_received_stock_has_matching_movement(client):
    create_stock()

    batch = Batch.query.first()
    movement = Movement.query.first()

    assert movement.batch_id == batch.batch_id
    assert movement.type == "receive"
    assert movement.quantity == batch.quantity_on_hand


def test_issue_stock_updates_database_quantity(client):
    result = create_stock()
    batch_id = result["batch"].batch_id

    issue = StockManager.issue_stock(batch_id, 30)

    assert issue["status_code"] == 200

    batch = db.session.get(Batch, batch_id)
    assert batch.quantity_on_hand == 70


def test_issue_stock_records_movement(client):
    result = create_stock()
    batch_id = result["batch"].batch_id

    StockManager.issue_stock(batch_id, 30)

    movements = Movement.query.order_by(Movement.at.asc()).all()

    assert len(movements) == 2
    assert any(
    movement.type == "issue" and movement.quantity == -30
    for movement in movements
)

    issue_movement = next(
    movement for movement in movements
    if movement.type == "issue"
    )

    assert issue_movement.quantity == -30


def test_issue_stock_rejects_insufficient_quantity(client):
    result = create_stock()
    batch_id = result["batch"].batch_id

    issue = StockManager.issue_stock(batch_id, 150)

    assert issue["status_code"] == 409

    batch = db.session.get(Batch, batch_id)
    assert batch.quantity_on_hand == 100

def test_view_movements(client):
    create_stock()

    movements = StockManager.view_movements()

    assert len(movements) == 1
    assert movements[0]["type"] == "receive"
    assert movements[0]["quantity"] == "100.00"
