
from datetime import datetime
from zoneinfo import ZoneInfo

from app import create_app
from extensions import db
from models import (
    Product, ProductBarcode, Batch, MedicationOrder,
    Movement, ControlledLedger, Administration, DiscrepancyCase
)
from storage import build_sample_data

TIMEZONE = ZoneInfo("Asia/Kolkata")


def mysql_datetime(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)

    if value.tzinfo is not None:
        value = value.astimezone(TIMEZONE).replace(tzinfo=None)

    return value


def seed_database():
    data = build_sample_data()

    models = [
        Product, ProductBarcode, Batch, MedicationOrder,
        Movement, ControlledLedger, Administration, DiscrepancyCase
    ]

    for model in models:
        if db.session.query(model).count() > 0:
            raise ValueError(
                f"{model.__tablename__} already contains records. "
                "Import stopped to prevent duplicates."
            )

    try:
        for item in data["products"]:
            db.session.add(Product(
                product_id=item["product_id"],
                name=item["name"],
                form=item["form"],
                strength=item["strength"],
                controlled_schedule=item["controlled_schedule"],
                standard_unit=item["standard_unit"]
            ))

            for barcode in item["barcodes"]:
                db.session.add(ProductBarcode(
                    barcode=barcode,
                    product_id=item["product_id"],
                    symbology="local"
                ))

        for item in data["batches"]:
            db.session.add(Batch(
                batch_id=item["batch_id"],
                product_id=item["product_id"],
                lot_number=item["lot_number"],
                expiry_date=item["expiry_date"],
                quantity_on_hand=item["quantity_on_hand"],
                location=item["location"],
                status=item["status"],
                received_at=mysql_datetime(item["received_at"])
            ))

        for item in data["orders"]:
            db.session.add(MedicationOrder(
                order_id=item["order_id"],
                patient_id=item["patient_id"],
                product_id=item["product_id"],
                dose=item["dose"],
                unit=item["unit"],
                route=item["route"],
                scheduled_time=mysql_datetime(item["scheduled_time"]),
                status=item["status"]
            ))

        for item in data["movements"]:
            db.session.add(Movement(
                movement_id=item["movement_id"],
                batch_id=item["batch_id"],
                type=item["type"],
                quantity=item["quantity"],
                order_id=item["order_id"],
                actor_id=item["actor_id"],
                reason=item["reason"],
                at=mysql_datetime(item["at"])
            ))

        for item in data["ledger"]:
            db.session.add(ControlledLedger(
                entry_id=item["entry_id"],
                product_id=item["product_id"],
                location=item["location"],
                movement_id=item["movement_id"],
                running_balance=item["running_balance"]
            ))

        db.session.commit()
        print("Sample data imported successfully.")

    except Exception:
        db.session.rollback()
        raise


if __name__ == "__main__":
    app = create_app()

    with app.app_context():
        seed_database()
