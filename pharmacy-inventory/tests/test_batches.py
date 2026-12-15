import pytest
from stock import add_batch, view_batches
import stock.batches as batch_module
from datetime import date, timedelta

def future_date(days=365):
    return (date.today() + timedelta(days=days)).isoformat()
@pytest.fixture(autouse=True)
def reset_batches():
    batch_module.batches.clear()
@pytest.fixture
def data():
    return []

def add_valid_batch():
    return add_batch(
        batch_id="B001",
        product_id="P001",
        lot_number="LOT101",
        expiry_date="2027-05-10",
        quantity_on_hand=100,
        location="WARD-3"
    )


def test_t02_setup_batches_with_60_and_200_day_expiry():
    early = add_batch("B001", "P001", "LOT-A", future_date(60), 100, "PHARMACY")
    late = add_batch("B002", "P001", "LOT-B", future_date(200), 100, "PHARMACY")
    assert early["expiry_date"] == date.today() + timedelta(days=60)
    assert late["expiry_date"] == date.today() + timedelta(days=200)

def test_add_batch_success(data):
    batch = add_valid_batch()

    assert batch["batch_id"] == "B001"
    assert batch["product_id"] == "P001"
    assert batch["lot_number"] == "LOT101"
    assert batch["quantity_on_hand"] == 100
    assert batch["status"] == "available"

def test_batch_has_received_at():
    batch = add_valid_batch()

    assert "received_at" in batch
    assert batch["received_at"] is not None

def test_duplicate_batch_id_blocks():
    add_valid_batch()
    with pytest.raises(ValueError, match="Batch ID already exists"):
        add_valid_batch()

def test_invalid_expiry_date_blocks():
    with pytest.raises(ValueError, match="Invalid date format"):
        add_batch("B002", "P001", "LOT102", "10-05-2027", 100, "WARD-3")

def test_expired_batch_blocks():
    with pytest.raises(ValueError, match="expired"):
        add_batch("B003", "P001", "LOT103", "2020-01-01", 100, "WARD-3")

def test_zero_quantity_blocks():
    with pytest.raises(ValueError, match="Quantity must be greater than zero"):
        add_batch("B004", "P001", "LOT104", "2027-05-10", 0, "WARD-3")

def test_negative_quantity_blocks():
    with pytest.raises(ValueError, match="Quantity must be greater than zero"):
        add_batch("B005", "P001", "LOT105", "2027-05-10", -10, "WARD-3")

def test_view_batches_returns_batches():
    add_valid_batch()
    result = view_batches()
    assert len(result) >= 1
    assert result[0]["batch_id"] == "B001"

def test_view_batches_empty():
    assert view_batches() == []

def test_stream_batches():
    from stock.batches import stream_batches

    add_valid_batch()

    result = list(stream_batches())

    assert len(result) == 1
    assert result[0]["batch_id"] == "B001"


def test_batch_string_representation():
    add_valid_batch()

    batch = batch_module.batches[0]

    assert str(batch_module.Batch(
        batch_id=batch["batch_id"],
        product_id=batch["product_id"],
        lot_number=batch["lot_number"],
        expiry_date=batch["expiry_date"],
        quantity_on_hand=batch["quantity_on_hand"],
        location=batch["location"],
        status=batch["status"],
        received_at=batch["received_at"]
    )) == "Batch: B001 | Product: P001"