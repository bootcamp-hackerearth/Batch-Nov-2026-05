import json
import uuid
from decimal import Decimal
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_FILE = os.path.join(HERE, "sample_data.json")
DATA_FILE = os.path.join(HERE, "data.json")

LIST_KEYS = ("products", "orders", "batches", "movements",
             "administrations", "ledger", "handovers", "discrepancies")

def record_sample_ledger(data, movement):
    product = next(
        item for item in data["products"]
        if item["product_id"] == movement["product_id"]
    )

    if (product["controlled_schedule"] or "").lower() in ("", "none"):
        return

    batch = next(
        item for item in data["batches"]
        if item["batch_id"] == movement["batch_id"]
    )

    balance = sum(
        Decimal(str(item["quantity"]))
        for item in data["movements"]
        if item["product_id"] == product["product_id"]
        and next(
            b for b in data["batches"]
            if b["batch_id"] == item["batch_id"]
        )["location"] == batch["location"]
    )

    data["ledger"].append({
        "entry_id": str(uuid.uuid4()),
        "product_id": product["product_id"],
        "location": batch["location"],
        "movement_id": movement["movement_id"],
        "running_balance": balance
    })

def build_sample_data(path=SAMPLE_FILE, now=None):
    
    now = now or datetime.now(INDIA_TIMEZONE)
    with open(path) as f:
        sample = json.load(f)

    data = {key: [] for key in LIST_KEYS}
    data["products"] = sample["products"]

    for number, item in enumerate(sample["batches"], start=1):
        batch_id = "B" + str(number).zfill(3)
        near = item["expiry_in_days"] <= 30            
        data["batches"].append({
            "batch_id": batch_id,
            "product_id": item["product_id"],
            "lot_number": item["lot_number"],
            "expiry_date": now.date() + timedelta(days=item["expiry_in_days"]),
            "quantity_on_hand": item["quantity"],
            "location": item["location"],
            "status": "near_expiry" if near else "available",
            "received_at": now,
            "note": ""
        })

        movement = {
            "movement_id": "M" + str(len(data["movements"]) + 1).zfill(3),
            "batch_id": batch_id,
            "product_id": item["product_id"],
            "type": "receive",
            "quantity": item["quantity"],
            "reason": "Sample stock",
            "order_id": None,
            "actor_id": "sample-data",
            "at": now.isoformat()
        }

        data["movements"].append(movement)
        record_sample_ledger(data, movement)

    for item in sample["orders"]:
        scheduled = now + timedelta(minutes=item["scheduled_in_minutes"])
        data["orders"].append({
            "order_id": item["order_id"],
            "patient_id": item["patient_id"],
            "product_id": item["product_id"],
            "dose": item["dose"],
            "unit": item["unit"],
            "route": item["route"],
            "scheduled_time": scheduled.isoformat(),
            "status": "active"
        })
    return data

def _to_text(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError("Cannot save " + str(type(value)))

def save_data(data, path=DATA_FILE):
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=_to_text)

def load_data(path=DATA_FILE):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        data = json.load(f)
    for key in LIST_KEYS:
        data.setdefault(key, [])
    for batch in data["batches"]:                      
        batch["expiry_date"] = date.fromisoformat(batch["expiry_date"])
        batch["received_at"] = datetime.fromisoformat(batch["received_at"])
    return data

def attach_stock(data, batches, movements):
    batches[:] = data["batches"]
    movements[:] = data["movements"]
    data["batches"] = batches
    data["movements"] = movements

def open_data(batches, movements, path=DATA_FILE, sample_path=SAMPLE_FILE, fresh=False):
    data = None if fresh else load_data(path)
    if data is None:
        data = build_sample_data(sample_path)
    attach_stock(data, batches, movements)
    return data