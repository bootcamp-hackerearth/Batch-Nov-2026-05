
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal
import uuid


NEAR_EXPIRY_DAYS = 30
INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")


class DispensingManager:

    def __init__(self, data):
        self._data = data

    def parse_date(self, value):
        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        return date.fromisoformat(str(value)[:10])

    def parse_received_at(self, value):
        if isinstance(value, str):
            value = datetime.fromisoformat(value)

        if value.tzinfo is None:
            raise ValueError("received_at must include timezone.")

        return value.astimezone(timezone.utc)

    def find_active_order(self, order_id):
        for order in self._data["medication_order"]:
            if order.get("order_id") == order_id:
                if order.get("status") != "active":
                    raise ValueError(
                        f"Order '{order_id}' is not active."
                    )
                return order

        raise ValueError(f"Order '{order_id}' was not found.")

    def can_use_batch(self, batch, today_date):
        status = batch.get("status")

        if status not in ("available", "near_expiry"):
            return False

        quantity = Decimal(
            str(batch.get("quantity_on_hand", 0))
        )

        if quantity <= Decimal("0"):
            return False

        expiry_date = self.parse_date(batch["expiry_date"])

        if expiry_date <= today_date:
            return False

        return True

    def get_fefo_batches(self, product_id, today_date):
        usable_batches = []

        for batch in self._data["batch"]:
            if batch.get("product_id") == product_id:
                if self.can_use_batch(batch, today_date):
                    usable_batches.append(batch)

        usable_batches.sort(
            key=lambda batch: (
                self.parse_date(batch["expiry_date"]),
                self.parse_received_at(batch["received_at"])
            )
        )

        return usable_batches

    def is_controlled(self, product_id):
        for product in self._data["product"]:
            if product.get("product_id") == product_id:
                schedule = product.get("controlled_schedule")

                if schedule is None:
                    return False

                return str(schedule).strip().lower() not in (
                    "", "none"
                )

        return False

    def get_last_ledger_balance(self, product_id, location):
        for entry in reversed(self._data["controlled_ledger"]):
            if entry.get("product_id") == product_id:
                if entry.get("location") == location:
                    return Decimal(
                        str(entry["running_balance"])
                    )

        return Decimal("0")

    def dispense_medication(
        self,
        order_id,
        quantity,
        actor_id,
        current_time=None
    ):
        requested_qty = Decimal(str(quantity))

        if requested_qty <= Decimal("0"):
            raise ValueError(
                "Quantity to dispense must be greater than zero."
            )

        order = self.find_active_order(order_id)
        product_id = order["product_id"]

        if current_time is None:
            now_dt = datetime.now(INDIA_TIMEZONE)
        elif current_time.tzinfo is None:
            now_dt = current_time.replace(
                tzinfo=INDIA_TIMEZONE
            )
        else:
            now_dt = current_time.astimezone(INDIA_TIMEZONE)

        today_date = now_dt.date()
        now_iso = now_dt.isoformat()

        fefo_batches = self.get_fefo_batches(
            product_id, today_date
        )

        total_available = Decimal("0")

        for batch in fefo_batches:
            total_available += Decimal(
                str(batch["quantity_on_hand"])
            )

        if total_available < requested_qty:
            raise ValueError("Not enough available stock.")

        controlled_item = self.is_controlled(product_id)

        remaining_qty = requested_qty
        batch_updates = []
        new_movements = []
        new_ledger_entries = []
        ledger_balances = {}

        for batch in fefo_batches:
            if remaining_qty == Decimal("0"):
                break

            batch_qty = Decimal(
                str(batch["quantity_on_hand"])
            )

            take_qty = min(batch_qty, remaining_qty)
            updated_qty = batch_qty - take_qty

            signed_qty = -take_qty
            movement_id = str(uuid.uuid4())

            movement = {
                "movement_id": movement_id,
                "batch_id": batch["batch_id"],
                "type": "dispense",
                "quantity": signed_qty,
                "order_id": order_id,
                "actor_id": actor_id,
                "at": now_iso
            }

            batch_updates.append((batch, updated_qty))
            new_movements.append(movement)

            if controlled_item:
                location = batch["location"]

                if location not in ledger_balances:
                    ledger_balances[location] = (
                        self.get_last_ledger_balance(
                            product_id, location
                        )
                    )

                new_balance = (
                    ledger_balances[location] + signed_qty
                )

                ledger_balances[location] = new_balance

                ledger_entry = {
                    "entry_id": str(uuid.uuid4()),
                    "product_id": product_id,
                    "location": location,
                    "movement_id": movement_id,
                    "quantity": signed_qty,
                    "running_balance": new_balance,
                    "at": now_iso
                }

                new_ledger_entries.append(ledger_entry)

            remaining_qty -= take_qty

        for batch, updated_qty in batch_updates:
            batch["quantity_on_hand"] = updated_qty

            if updated_qty == Decimal("0"):
                batch["status"] = "empty"

        self._data["movement"].extend(new_movements)

        if controlled_item:
            self._data["controlled_ledger"].extend(
                new_ledger_entries
            )

        return new_movements


def dispense_medication(
    data,
    order_id,
    quantity,
    actor_id,
    current_time=None
):
    manager = DispensingManager(data)

    return manager.dispense_medication(
        order_id,
        quantity,
        actor_id,
        current_time
    )
