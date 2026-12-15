
from dataclasses import dataclass
from datetime import datetime, date
from zoneinfo import ZoneInfo
import logging
import time
from functools import wraps

class InventoryRecord:
    def __str__(self):
        return f"{self.__class__.__name__}: {self.batch_id}"


@dataclass
class Batch(InventoryRecord):
    batch_id: str
    product_id: str
    lot_number: str
    expiry_date: date
    quantity_on_hand: int
    location: str
    status: str
    received_at: datetime

    def __str__(self):
        return f"{super().__str__()} | Product: {self.product_id}"

    def to_dict(self):
        return {
            "batch_id": self.batch_id,
            "product_id": self.product_id,
            "lot_number": self.lot_number,
            "expiry_date": self.expiry_date,
            "quantity_on_hand": self.quantity_on_hand,
            "location": self.location,
            "status": self.status,
            "received_at": self.received_at,
        }


batches = []


def add_batch(
    batch_id,
    product_id,
    lot_number,
    expiry_date,
    quantity_on_hand,
    location
):
    for batch in batches:
        if batch["batch_id"] == batch_id:
            raise ValueError("Batch ID already exists.")

    try:
        expiry = datetime.strptime(
            expiry_date, "%Y-%m-%d"
        ).date()
    except ValueError:
        raise ValueError("Invalid date format. Use YYYY-MM-DD.")

    if expiry < date.today():
        raise ValueError("Cannot add a batch with an expired date.")

    if quantity_on_hand <= 0:
        raise ValueError("Quantity must be greater than zero.")

    today = date.today()
    days_remaining = (expiry - today).days

    if days_remaining <= 30:
        status = "near_expiry"
    else:
        status = "available"

    batch = Batch(
        batch_id=batch_id,
        product_id=product_id,
        lot_number=lot_number,
        expiry_date=expiry,
        quantity_on_hand=quantity_on_hand,
        location=location,
        status=status,
        received_at=datetime.now(ZoneInfo("Asia/Kolkata"))
    ).to_dict()

    batches.append(batch)

    return batch


def view_batches():
    return batches.copy()


logger = logging.getLogger(__name__)


def timed(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            yield from func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            logger.info("%s completed in %.6f seconds", func.__name__, elapsed)

    return wrapper


@timed
def stream_batches():
    for batch in batches:
        yield batch.copy()