"""
F-04: Bedside verification 

At administration the nurse scans the patient wristband and the product barcode.
The system checks patient, product, dose, route and time window against the
active medication order. Any mismatch blocks administration and is logged.
No override is allowed (rule R-01).

"""

import uuid

from dataclasses import dataclass
from datetime import datetime, timedelta, date

WINDOW = timedelta(minutes=60)          #  scheduled time +/- 60 minutes
USABLE_BATCH_STATUSES = {"available", "near_expiry"}   

@dataclass
class Administration:
    admin_id: str
    order_id: str
    batch_id: str | None
    scanned_patient_id: str
    scanned_barcode: str
    result: str
    block_reason: str | None
    at: str

    def to_dict(self):
        return {
            "admin_id": self.admin_id,
            "order_id": self.order_id,
            "batch_id": self.batch_id,
            "scanned_patient_id": self.scanned_patient_id,
            "scanned_barcode": self.scanned_barcode,
            "result": self.result,
            "block_reason": self.block_reason,
            "at": self.at,
        }


def find_order(data, order_id):
    for order in data.get("orders", []):
        if order["order_id"] == order_id:
            return order
    return None


def find_product_by_barcode(data, barcode):
    for product in data.get("products", []):
        if barcode in product.get("barcodes", []):
            return product
    return None


def find_batch(data, batch_id):
    for batch in data.get("batches", []):
        if batch["batch_id"] == batch_id:
            return batch
    return None


def to_datetime(value):
    """Accept a datetime or an ISO string """
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


def to_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)



def _check(data, order_id, scanned_patient_id, scanned_barcode, dose, route, at, batch_id):
    """Return None if everything matches, otherwise the block reason."""

    # 1. Order must exist and be active
    order = find_order(data, order_id)
    if order is None or order.get("status") != "active":
        return "order not active"

    # 2. Barcode must belong to a known product (T-08)
    product = find_product_by_barcode(data, scanned_barcode)
    if product is None:
        return "unknown product"

    # 3. Right patient (T-01)
    if scanned_patient_id != order["patient_id"]:
        return "patient mismatch"

    # 4. Right medicine
    if product["product_id"] != order["product_id"]:
        return "product mismatch"

    # 5. Right dose - tolerance 0, must be exactly equal
    if float(dose) != float(order["dose"]):
        return "dose mismatch"

    # 6. Right route
    if route.strip().lower() != order["route"].strip().lower():
        return "route mismatch"

    # 7. Right time: within scheduled_time +/- 60 minutes (T-06)
    scheduled = to_datetime(order["scheduled_time"])
    if abs(to_datetime(at) - scheduled) > WINDOW:
        return "outside window"

    # 8. Batch must be usable - never quarantined or expired (R-03)
    if batch_id is not None:
        batch = find_batch(data, batch_id)
        if batch is None or batch["product_id"] != product["product_id"]:
            return "batch not usable"
        if batch.get("status") not in USABLE_BATCH_STATUSES:
            return "batch not usable"
        if to_date(batch["expiry_date"]) <= to_datetime(at).date():
            return "batch not usable"

    return None



def verify_and_administer(data, order_id, scanned_patient_id, scanned_barcode,
                          dose, route, at=None, batch_id=None):
    """
    Verify at bedside and administer.

    Returns:
        {"status_code": 200, "result": "administered", "admin_id": ...}
        {"status_code": 409, "result": "blocked", "block_reason": ..., "admin_id": ...}

    Every attempt (allowed or blocked) is written to data["administrations"].
    There is deliberately no override parameter (R-01).
    """
    at = to_datetime(at) if at is not None else datetime.now().astimezone()
    block_reason = _check(data, order_id, scanned_patient_id, scanned_barcode,
                          dose, route, at, batch_id)
    result = "blocked" if block_reason else "administered"

    record = Administration(
    admin_id=str(uuid.uuid4()),
    order_id=order_id,
    batch_id=batch_id,
    scanned_patient_id=scanned_patient_id,
    scanned_barcode=scanned_barcode,
    result=result,
    block_reason=block_reason,
    at=at.isoformat(),
    ).to_dict()
    data.setdefault("administrations", []).append(record)

    if block_reason:
        return {"status_code": 409, "result": "blocked",
                "block_reason": block_reason, "admin_id": record["admin_id"]}

    order = find_order(data, order_id)
    order["status"] = "completed"

    return {"status_code": 200, "result": "administered", "admin_id": record["admin_id"]}
