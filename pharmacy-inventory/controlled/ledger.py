"""
F-06 : Controlled substance ledger

For each controlled product AND location, every movement is recorded with a
running balance - like a bank passbook:

    receive  +20  -> balance 20
    dispense  -2  -> balance 18
    return    +1  -> balance 19

Entries are append-only : we only ever add rows, never edit or delete.

"""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from dataclasses import dataclass

TIMEZONE = ZoneInfo("Asia/Kolkata")

@dataclass
class ControlledLedger:
    entry_id: str
    product_id: str
    location: str
    movement_id: str
    quantity: int
    running_balance: int
    at: str

    def to_dict(self):
        return {
            "entry_id": self.entry_id,
            "product_id": self.product_id,
            "location": self.location,
            "movement_id": self.movement_id,
            "quantity": self.quantity,
            "running_balance": self.running_balance,
            "at": self.at,
        }


def now_local():
    return datetime.now(TIMEZONE).replace(tzinfo=None)


def find_product(data, product_id):
    for product in data.get("products", []):
        if product["product_id"] == product_id:
            return product
    return None


def find_batch(data, batch_id):
    for batch in data.get("batches", []):
        if batch["batch_id"] == batch_id:
            return batch
    return None


def is_controlled(product):
    """A product is controlled if controlled_schedule is set ."""
    if product is None:
        return False
    schedule = product.get("controlled_schedule")
    if schedule is None or schedule.strip() == "" or schedule.strip().lower() == "none":
        return False
    return True


def get_ledger_balance(data, product_id, location):
    """Current balance = running_balance of the LAST entry for this product + location."""
    balance = 0
    for entry in data.get("ledger", []):
        if entry["product_id"] == product_id and entry["location"] == location:
            balance = entry["running_balance"]
    return balance


def add_ledger_entry(data, product_id, location, movement_id, quantity, at=None):

    new_balance = get_ledger_balance(data, product_id, location) + quantity
    if new_balance < 0:
        raise ValueError(
            f"ledger balance for {product_id} at {location} cannot go below 0")

    entry = ControlledLedger(
    entry_id=str(uuid.uuid4()),
    product_id=product_id,
    location=location,
    movement_id=movement_id,
    quantity=quantity,
    running_balance=new_balance,
    at=(at or now_local()).isoformat() if not isinstance(at, str) else at,
    ).to_dict()
    data.setdefault("ledger", []).append(entry)
    return entry


def record_movement_in_ledger(data, movement):
    """Record a movement in the controlled substance ledger if applicable."""

    batch = find_batch(data, movement["batch_id"])
    if batch is None:
        raise ValueError(f"unknown batch {movement['batch_id']}")

    product = find_product(data, batch["product_id"])
    if not is_controlled(product):
        return None

    return add_ledger_entry(data, batch["product_id"], batch["location"],
                            movement["movement_id"], movement["quantity"],
                            at=movement.get("at"))

