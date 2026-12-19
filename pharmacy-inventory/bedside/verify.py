import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from extensions import db
from models import (
    MedicationOrder,
    ProductBarcode,
    Batch,
    Movement,
    Administration,
)

from controlled.ledger import add_ledger_entry

TIMEZONE = ZoneInfo("Asia/Kolkata")
ADMIN_WINDOW_MINUTES = 60


class BedsideVerifier:

    @staticmethod
    def verify_and_administer(
        order_id,
        patient_id,
        barcode,
        dose,
        route,
        actor_id,
        requested_batch_id=None
    ):
        admin_id = str(uuid.uuid4())

        order = db.session.get(MedicationOrder, order_id)

        if order is None:
            return {"status_code": 404, "error": "Medication order not found"}

        def block(reason, batch_id=None):
            try:
                record = Administration(
                    admin_id=admin_id,
                    order_id=order_id,
                    batch_id=batch_id,
                    scanned_patient_id=patient_id,
                    scanned_barcode=barcode,
                    result="blocked",
                    block_reason=reason,
                )
                db.session.add(record)
                db.session.commit()

                return {
                    "status_code": 409,
                    "admin_id": admin_id,
                    "result": "blocked",
                    "block_reason": reason,
                }
            except Exception:
                db.session.rollback()
                return {
                    "status_code": 500,
                    "error": "Unable to record blocked administration"
                }

        if order.status != "active":
            return block("order not active")

        if patient_id != order.patient_id:
            return block("patient mismatch")

        barcode_record = db.session.get(ProductBarcode, barcode)

        if barcode_record is None:
            return block("unknown product")

        if barcode_record.product_id != order.product_id:
            return block("product mismatch")

        if dose != order.dose:
            return block("dose mismatch")

        if route.strip().lower() != order.route.strip().lower():
            return block("route mismatch")

        now = datetime.now(TIMEZONE).replace(tzinfo=None)

        if abs(now - order.scheduled_time) > timedelta(
            minutes=ADMIN_WINDOW_MINUTES
        ):
            return block("outside window")

        if requested_batch_id:
            batch = db.session.get(Batch, requested_batch_id)
        else:
            previous_dispense = (
                Movement.query.filter_by(
                    order_id=order_id,
                    type="dispense"
                )
                .order_by(Movement.at.desc())
                .first()
            )

            batch = (
                db.session.get(Batch, previous_dispense.batch_id)
                if previous_dispense else None
            )

        if batch is None or batch.product_id != order.product_id:
            return block("no valid dispensed batch")

        dispense_record = Movement.query.filter_by(
            order_id=order_id,
            batch_id=batch.batch_id,
            type="dispense"
        ).first()

        if dispense_record is None:
            return block("batch not dispensed for this order")

        if batch.status == "quarantined":
            return block("batch quarantined", batch.batch_id)

        if batch.expiry_date <= now.date():
            return block("batch expired", batch.batch_id)

        try:
            administration = Administration(
                admin_id=admin_id,
                order_id=order_id,
                batch_id=batch.batch_id,
                scanned_patient_id=patient_id,
                scanned_barcode=barcode,
                result="administered",
                block_reason=None,
            )

            movement = Movement(
                movement_id=str(uuid.uuid4()),
                batch_id=batch.batch_id,
                type="administer",
                quantity=0,
                order_id=order_id,
                actor_id=actor_id,
                reason="Administration recorded; stock deducted during dispensing",
            )

            order.status = "completed"

            db.session.add(administration)
            db.session.add(movement)
            db.session.flush()

            add_ledger_entry(movement)

            db.session.commit()

            return {
                "status_code": 200,
                "admin_id": admin_id,
                "result": "administered",
                "order_id": order_id,
                "batch_id": batch.batch_id,
                "movement_id": movement.movement_id,
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 500,
                "error": "Administration could not be recorded"
            }
