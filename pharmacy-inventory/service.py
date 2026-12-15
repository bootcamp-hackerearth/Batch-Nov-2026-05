"""
Reusable OOP service layer wrapping the Pharmacy Inventory domain modules.
Both the CLI (main.py) and Flask API (api/app.py) can share this service.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo
import uuid

from bedside.verify import verify_and_administer
from catalogue.master import add_barcode, create_product, get_product, list_products
from controlled.handover import shift_handover
from controlled.ledger import record_movement_in_ledger
from dispense.fefo import dispense_medication
from expiry.job import get_near_expiry_warnings, run_expiry_job
from models import Batch, Movement

INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")


class PharmacyService:
    """Encapsulates inventory state and exposes reusable domain operations."""

    def __init__(self, data: dict):
        self.data = data
        for key in ("products", "orders", "batches", "movements",
                    "administrations", "ledger", "handovers", "discrepancies"):
            self.data.setdefault(key, [])

    @property
    def fefo_data(self) -> dict:
        """Adapter view using singular keys expected by dispense/fefo.py."""
        return {
            "product": self.data["products"],
            "batch": self.data["batches"],
            "medication_order": self.data["orders"],
            "movement": self.data["movements"],
            "controlled_ledger": self.data["ledger"],
        }

    def create_product(self, *args, **kwargs):
        return create_product(self.data, *args, **kwargs)

    def get_product(self, product_id: str):
        return get_product(self.data, product_id)

    def list_products(self, **kwargs):
        return list_products(self.data, **kwargs)

    def add_barcode(self, product_id: str, barcode: str, symbology: str = "local"):
        return add_barcode(self.data, product_id, barcode, symbology)

    def receive_stock(self, product_id: str, lot_number: str, expiry_date: str,
                      quantity: float, location: str, actor_id: str = "api") -> dict:
        """Receive stock into a new UUID-keyed batch and append a receive movement."""
        if not any(p["product_id"] == product_id for p in self.data["products"]):
            raise ValueError("Product ID does not exist.")

        expiry = datetime.strptime(expiry_date, "%Y-%m-%d").date()
        if expiry < date.today():
            raise ValueError("expiry in the past")

        if float(quantity) <= 0:
            raise ValueError("Quantity must be greater than zero.")

        batch = Batch(
            batch_id=str(uuid.uuid4()),
            product_id=product_id,
            lot_number=lot_number,
            expiry_date=expiry,
            quantity_on_hand=quantity,
            location=location,
            status="available",
            received_at=datetime.now(INDIA_TIMEZONE),
        ).to_dict()
        self.data["batches"].append(batch)

        movement = Movement(
            movement_id=str(uuid.uuid4()),
            batch_id=batch["batch_id"],
            type="receive",
            quantity=quantity,
            order_id=None,
            actor_id=actor_id,
            at=datetime.now(INDIA_TIMEZONE).isoformat(),
        ).to_dict()
        self.data["movements"].append(movement)
        record_movement_in_ledger(self.data, movement)

        return batch

    def dispense(self, order_id: str, quantity, actor_id: str = "api", current_time=None):
        return dispense_medication(
            self.fefo_data, order_id, quantity, actor_id, current_time=current_time
        )

    def verify_and_administer(self, *args, **kwargs):
        return verify_and_administer(self.data, *args, **kwargs)

    def run_expiry_job(self, today=None):
        return run_expiry_job(self.data, today=today)

    def get_near_expiry_warnings(self, today=None):
        return get_near_expiry_warnings(self.data, today=today)

    def shift_handover(self, *args, **kwargs):
        return shift_handover(self.data, *args, **kwargs)
