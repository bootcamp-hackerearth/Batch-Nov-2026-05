"""Seed demo products, barcodes, and active orders for Postman testing."""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from db import DatabaseManager
from models import MedicationOrder, Product, ProductBarcode

TZ = ZoneInfo("Asia/Kolkata")


def seed_demo_data(database_url=None):
    db = DatabaseManager(database_url=database_url)
    db.init_db()
    now = datetime.now(TZ)

    with db.get_session() as session:
        if session.get(Product, "P001") is None:
            session.add(Product(
                product_id="P001",
                name="Paracetamol",
                form="tablet",
                strength="500mg",
                controlled_schedule=None,
                standard_unit="tablet",
            ))
        if session.get(Product, "P005") is None:
            session.add(Product(
                product_id="P005",
                name="Morphine",
                form="injection",
                strength="10mg",
                controlled_schedule="X",
                standard_unit="ml",
            ))
        if session.get(ProductBarcode, "8901001") is None:
            session.add(ProductBarcode(
                barcode="8901001",
                product_id="P001",
                symbology="GTIN-14",
            ))
        if session.get(ProductBarcode, "8901005") is None:
            session.add(ProductBarcode(
                barcode="8901005",
                product_id="P005",
                symbology="GTIN-14",
            ))
        if session.get(MedicationOrder, "ORD-1") is None:
            session.add(MedicationOrder(
                order_id="ORD-1",
                patient_id="PAT-1",
                product_id="P001",
                dose=Decimal("500"),
                unit="mg",
                route="oral",
                scheduled_time=now,
                status="active",
            ))
        if session.get(MedicationOrder, "ORD-2") is None:
            session.add(MedicationOrder(
                order_id="ORD-2",
                patient_id="PAT-2",
                product_id="P005",
                dose=Decimal("10"),
                unit="mg",
                route="IV",
                scheduled_time=now,
                status="active",
            ))
        session.commit()

    print("Demo data seeded successfully.")


if __name__ == "__main__":
    seed_demo_data()
