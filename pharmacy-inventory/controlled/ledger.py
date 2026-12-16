
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo


TIMEZONE = ZoneInfo("Asia/Kolkata")


class ControlledDrugLedger:

    TIMEZONE = TIMEZONE

    def now_local(self):
        return datetime.now(self.TIMEZONE).replace(tzinfo=None)

    def find_product(self, data, product_id):
        for product in data.get("products", []):
            if product["product_id"] == product_id:
                return product
        return None

    def find_batch(self, data, batch_id):
        for batch in data.get("batches", []):
            if batch["batch_id"] == batch_id:
                return batch
        return None

    def is_controlled(self, product):
        if product is None:
            return False

        schedule = product.get("controlled_schedule")

        if schedule is None or schedule.strip() == "" or schedule.strip().lower() == "none":
            return False

        return True

    def get_ledger_balance(self, data, product_id, location):
        balance = 0

        for entry in data.get("ledger", []):
            if (
                entry["product_id"] == product_id
                and entry["location"] == location
            ):
                balance = entry["running_balance"]

        return balance

    def add_ledger_entry(
        self, data, product_id, location, movement_id, quantity, at=None
    ):

        new_balance = (
            self.get_ledger_balance(data, product_id, location) + quantity
        )

        if new_balance < 0:
            raise ValueError(
                f"ledger balance for {product_id} at {location} cannot go below 0"
            )

        if isinstance(at, str):
            timestamp = at
        else:
            timestamp = (at or self.now_local()).isoformat()

        entry = {
            "entry_id": str(uuid.uuid4()),
            "product_id": product_id,
            "location": location,
            "movement_id": movement_id,
            "quantity": quantity,
            "running_balance": new_balance,
            "at": timestamp,
        }

        data.setdefault("ledger", []).append(entry)

        return entry

    def record_movement_in_ledger(self, data, movement):

        batch = self.find_batch(data, movement["batch_id"])

        if batch is None:
            raise ValueError(f"unknown batch {movement['batch_id']}")

        product = self.find_product(data, batch["product_id"])

        if not self.is_controlled(product):
            return None

        return self.add_ledger_entry(
            data,
            batch["product_id"],
            batch["location"],
            movement["movement_id"],
            movement["quantity"],
            at=movement.get("at")
        )


# Backward compatibility wrappers

def now_local():
    return ControlledDrugLedger().now_local()


def find_product(data, product_id):
    return ControlledDrugLedger().find_product(data, product_id)


def find_batch(data, batch_id):
    return ControlledDrugLedger().find_batch(data, batch_id)


def is_controlled(product):
    return ControlledDrugLedger().is_controlled(product)


def get_ledger_balance(data, product_id, location):
    return ControlledDrugLedger().get_ledger_balance(
        data, product_id, location
    )


def add_ledger_entry(
    data, product_id, location, movement_id, quantity, at=None
):
    return ControlledDrugLedger().add_ledger_entry(
        data, product_id, location, movement_id, quantity, at
    )


def record_movement_in_ledger(data, movement):
    return ControlledDrugLedger().record_movement_in_ledger(data, movement)
