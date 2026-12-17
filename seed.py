"""
Loads the starter data from sample_data.json into the database.

The sample file uses "days from now" and "minutes from now" instead of fixed
dates, so the demo data always looks fresh whenever you load it.
"""

import json
import os
from datetime import timedelta

from clock import now
from database import db
from models import MedicationOrder
from services import ExpiryService, ProductService, StockService

SAMPLE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_data.json")


class Seeder:

    def __init__(self, path=SAMPLE_FILE):
        self.path = path
        self.products = ProductService()
        self.stock = StockService()

    def run(self):
        with open(self.path) as f:
            sample = json.load(f)

        start = now()

        for p in sample["products"]:
            self.products.create(p["product_id"], p["name"], p["form"], p["strength"],
                                 p["standard_unit"], p.get("controlled_schedule"),
                                 p.get("barcodes", []), p.get("reorder_level", 0))

        # receive_stock also writes the receive movement and the ledger row
        for b in sample["batches"]:
            expiry = (start + timedelta(days=b["expiry_in_days"])).date()
            self.stock.receive(b["product_id"], b["lot_number"], expiry,
                               b["quantity"], b["location"], actor_id="sample-data")

        for o in sample["orders"]:
            db.session.add(MedicationOrder(
                order_id=o["order_id"], patient_id=o["patient_id"],
                product_id=o["product_id"], dose=o["dose"], unit=o["unit"],
                route=o["route"], status="active",
                scheduled_time=start + timedelta(minutes=o["scheduled_in_minutes"]),
            ))
        db.session.commit()

        # set near_expiry flags right away instead of waiting for tonight's job
        ExpiryService().run()
