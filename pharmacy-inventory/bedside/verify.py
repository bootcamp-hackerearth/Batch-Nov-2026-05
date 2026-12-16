
import uuid
from datetime import datetime, timedelta, date


class BedsideVerificationService:

    WINDOW = timedelta(minutes=60)
    USABLE_BATCH_STATUSES = {"available", "near_expiry"}

    def __init__(self):
        pass

    def find_order(self, data, order_id):
        for order in data.get("orders", []):
            if order["order_id"] == order_id:
                return order
        return None

    def find_product_by_barcode(self, data, barcode):
        for product in data.get("products", []):
            if barcode in product.get("barcodes", []):
                return product
        return None

    def find_batch(self, data, batch_id):
        for batch in data.get("batches", []):
            if batch["batch_id"] == batch_id:
                return batch
        return None

    @staticmethod
    def to_datetime(value):
        if isinstance(value, datetime):
            return value
        return datetime.fromisoformat(value)

    @staticmethod
    def to_date(value):
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return date.fromisoformat(value)

    def _check(self, data, order_id, scanned_patient_id,
               scanned_barcode, dose, route, at, batch_id):

        order = self.find_order(data, order_id)

        if order is None or order.get("status") != "active":
            return "order not active"

        product = self.find_product_by_barcode(data, scanned_barcode)

        if product is None:
            return "unknown product"

        if scanned_patient_id != order["patient_id"]:
            return "patient mismatch"

        if product["product_id"] != order["product_id"]:
            return "product mismatch"

        if float(dose) != float(order["dose"]):
            return "dose mismatch"

        if route.strip().lower() != order["route"].strip().lower():
            return "route mismatch"

        scheduled = self.to_datetime(order["scheduled_time"])

        if abs(at - scheduled) > self.WINDOW:
            return "outside window"

        if batch_id is not None:
            batch = self.find_batch(data, batch_id)

            if batch is None or batch["product_id"] != product["product_id"]:
                return "batch not usable"

            if batch.get("status") not in self.USABLE_BATCH_STATUSES:
                return "batch not usable"

            if self.to_date(batch["expiry_date"]) <= at.date():
                return "batch not usable"

        return None

    def verify_and_administer(
        self,
        data,
        order_id,
        scanned_patient_id,
        scanned_barcode,
        dose,
        route,
        at=None,
        batch_id=None
    ):

        at = (
            self.to_datetime(at)
            if at is not None
            else datetime.now().astimezone()
        )

        block_reason = self._check(
            data,
            order_id,
            scanned_patient_id,
            scanned_barcode,
            dose,
            route,
            at,
            batch_id
        )

        result = "blocked" if block_reason else "administered"

        record = {
            "admin_id": str(uuid.uuid4()),
            "order_id": order_id,
            "batch_id": batch_id,
            "scanned_patient_id": scanned_patient_id,
            "scanned_barcode": scanned_barcode,
            "result": result,
            "block_reason": block_reason,
            "at": at.isoformat()
        }

        data.setdefault("administrations", []).append(record)

        if block_reason:
            return {
                "status_code": 409,
                "result": "blocked",
                "block_reason": block_reason,
                "admin_id": record["admin_id"]
            }

        order = self.find_order(data, order_id)
        order["status"] = "completed"

        return {
            "status_code": 200,
            "result": "administered",
            "admin_id": record["admin_id"]
        }

def verify_and_administer(
    data,
    order_id,
    scanned_patient_id,
    scanned_barcode,
    dose,
    route,
    at=None,
    batch_id=None
):
    service = BedsideVerificationService()

    return service.verify_and_administer(
        data,
        order_id,
        scanned_patient_id,
        scanned_barcode,
        dose,
        route,
        at,
        batch_id
    )
