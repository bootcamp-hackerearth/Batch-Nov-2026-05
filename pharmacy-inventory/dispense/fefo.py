from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal
import uuid

from dataclasses import dataclass

NEAR_EXPIRY_DAYS = 30
INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")
@dataclass
class MedicationOrder:
    order_id: str
    product_id: str
    status: str = "active"

    def to_dict(self):
        return {
            "order_id": self.order_id,
            "product_id": self.product_id,
            "status": self.status,
        }


def parse_date(value):
    """Convert a date or date string into a date object."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    return date.fromisoformat(str(value)[:10])

def parse_received_at(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)

    if value.tzinfo is None:
        raise ValueError("received_at must include timezone.")

    return value.astimezone(timezone.utc)

def find_active_order(orders, order_id):
    """Find an active medication order."""
    for order_data in orders:
        order = MedicationOrder(
            order_id=order_data["order_id"],
            product_id=order_data["product_id"],
            status=order_data.get("status", "active")
        )

        if order.order_id == order_id:
            if order.status != "active":
                raise ValueError(f"Order '{order_id}' is not active.")
            return order.to_dict()

    raise ValueError(f"Order '{order_id}' was not found.")

def can_use_batch(batch, today_date):
    """Check whether a batch is eligible for dispensing."""

    status = batch.get("status")

    if status not in ("available", "near_expiry"):
        return False

    quantity = Decimal(str(batch.get("quantity_on_hand", 0)))

    if quantity <= Decimal("0"):
        return False

    expiry_date = parse_date(batch["expiry_date"])

    if expiry_date <= today_date:
        return False

    return True


def get_fefo_batches(batches, product_id, today_date):
    """Get eligible batches in earliest-expiry-first order."""

    usable_batches = []

    for batch in batches:
        if batch.get("product_id") == product_id:
            if can_use_batch(batch, today_date):
                usable_batches.append(batch)

    # usable_batches.sort(key=lambda batch: parse_date(batch["expiry_date"]))
    usable_batches.sort(
    key=lambda batch: (
        parse_date(batch["expiry_date"]),
        parse_received_at(batch["received_at"])
    )
)

    return usable_batches


def is_controlled(products, product_id):
    """Check whether a product is a controlled medicine."""

    for product in products:
        if product.get("product_id") == product_id:
            schedule = product.get("controlled_schedule")

            if schedule is None:
                return False

            return str(schedule).strip().lower() not in ("", "none")

    return False


def get_last_ledger_balance(ledger_entries, product_id, location):
    """Get the latest ledger balance for a product and location."""

    for entry in reversed(ledger_entries):
        if entry.get("product_id") == product_id:
            if entry.get("location") == location:
                return Decimal(str(entry["running_balance"]))

    return Decimal("0")


def dispense_medication(data, order_id, quantity, actor_id, current_time=None):
    """Dispense medicine using FEFO and record stock movements."""

    requested_qty = Decimal(str(quantity))

    if requested_qty <= Decimal("0"):
        raise ValueError("Quantity to dispense must be greater than zero.")

    # 1. Check the medication order
    order = find_active_order(data["medication_order"], order_id)
    product_id = order["product_id"]

    # 2. Get the current time in India timezone
    if current_time is None:
        now_dt = datetime.now(INDIA_TIMEZONE)
    elif current_time.tzinfo is None:
        now_dt = current_time.replace(tzinfo=INDIA_TIMEZONE)
    else:
        now_dt = current_time.astimezone(INDIA_TIMEZONE)

    today_date = now_dt.date()
    now_iso = now_dt.isoformat()

    # 3. Find eligible batches using FEFO
    fefo_batches = get_fefo_batches(
        data["batch"], product_id, today_date
    )

    total_available = Decimal("0")

    for batch in fefo_batches:
        total_available += Decimal(str(batch["quantity_on_hand"]))

    if total_available < requested_qty:
        raise ValueError("Not enough available stock.")

    # 4. Check whether the medicine is controlled
    controlled_item = is_controlled(data["product"], product_id)

    # Prepare changes before updating stock
    remaining_qty = requested_qty
    batch_updates = []
    new_movements = []
    new_ledger_entries = []
    ledger_balances = {}

    for batch in fefo_batches:
        if remaining_qty == Decimal("0"):
            break

        batch_qty = Decimal(str(batch["quantity_on_hand"]))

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

        # Update the controlled ledger if required
        if controlled_item:
            location = batch["location"]

            if location not in ledger_balances:
                ledger_balances[location] = get_last_ledger_balance(
                    data["controlled_ledger"],
                    product_id,
                    location
                )

            new_balance = ledger_balances[location] + signed_qty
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

    # 5. Apply all prepared changes
    for batch, updated_qty in batch_updates:
        batch["quantity_on_hand"] = updated_qty

        if updated_qty == Decimal("0"):
            batch["status"] = "empty"

    data["movement"].extend(new_movements)

    if controlled_item:
        data["controlled_ledger"].extend(new_ledger_entries)

    # order["status"] = "dispensed"

    return new_movements