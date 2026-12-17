
import uuid
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from flask import Blueprint, request, jsonify

from extensions import db
from models import (
    Product,
    MedicationOrder,
    ProductBarcode,
    Batch,
    Movement,
    Administration,
    ControlledLedger,
)
administrations_bp = Blueprint("administrations", __name__)

TIMEZONE = ZoneInfo("Asia/Kolkata")
ADMIN_WINDOW_MINUTES = 60


@administrations_bp.route("/administrations/verify", methods=["POST"])
def verify_administration():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    order_id = data.get("order_id")
    patient_id = data.get("patient_wristband_id")
    barcode = data.get("scanned_barcode")
    dose = data.get("dose")
    route = data.get("route")
    actor_id = data.get("actor_id")
    requested_batch_id = data.get("batch_id")

    if not all([order_id, patient_id, barcode, route, actor_id]):
        return jsonify({"error": "Missing required fields"}), 400

    try:
        scanned_dose = Decimal(str(dose))
        if not scanned_dose.is_finite() or scanned_dose <= 0:
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        return jsonify({"error": "Dose must be a positive number"}), 422

    order = db.session.get(MedicationOrder, order_id)

    if order is None:
        return jsonify({"error": "Medication order not found"}), 404

    admin_id = str(uuid.uuid4())
    now = datetime.now(TIMEZONE).replace(tzinfo=None)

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

            return jsonify({
                "admin_id": admin_id,
                "result": "blocked",
                "block_reason": reason,
            }), 409

        except Exception:
            db.session.rollback()
            return jsonify({
                "error": "Unable to record blocked administration"
            }), 500

    if order.status != "active":
        return block("order not active")

    if patient_id != order.patient_id:
        return block("patient mismatch")

    barcode_record = db.session.get(ProductBarcode, barcode)

    if barcode_record is None:
        return block("unknown product")

    if barcode_record.product_id != order.product_id:
        return block("product mismatch")

    if scanned_dose != order.dose:
        return block("dose mismatch")

    if route.strip().lower() != order.route.strip().lower():
        return block("route mismatch")

    scheduled_time = order.scheduled_time
    difference = abs(now - scheduled_time)

    if difference > timedelta(minutes=ADMIN_WINDOW_MINUTES):
        return block("outside window")

    if requested_batch_id:
        batch = db.session.get(Batch, requested_batch_id)
    else:
        previous_dispense = (
            Movement.query
            .filter_by(order_id=order_id, type="dispense")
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
        type="dispense",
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

        # Record the administration event.
        # Stock was already deducted by the dispense operation.
        movement = Movement(
            movement_id=str(uuid.uuid4()),
            batch_id=batch.batch_id,
            type="administer",
            quantity=Decimal("0.00"),
            order_id=order_id,
            actor_id=actor_id,
            reason="Administration recorded; stock deducted during dispensing",
        )

        order.status = "completed"

        db.session.add(administration)
        db.session.add(movement)
        db.session.flush()

        # Record the administration event in the controlled ledger
        # without changing the existing balance.
        product = db.session.get(Product, order.product_id)
        schedule = (product.controlled_schedule or "").strip().lower()

        if schedule not in ("", "none"):
            balance = db.session.query(
                db.func.coalesce(
                    db.func.sum(Movement.quantity), 0
                )
            ).join(
                Batch, Movement.batch_id == Batch.batch_id
            ).filter(
                Batch.product_id == product.product_id,
                Batch.location == batch.location
            ).scalar()

            ledger_entry = ControlledLedger(
                entry_id=str(uuid.uuid4()),
                product_id=product.product_id,
                location=batch.location,
                movement_id=movement.movement_id,
                running_balance=balance
            )

            db.session.add(ledger_entry)

        db.session.commit()

        return jsonify({
            "admin_id": admin_id,
            "result": "administered",
            "order_id": order_id,
            "batch_id": batch.batch_id,
            "movement_id": movement.movement_id,
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Administration could not be recorded"}), 500


@administrations_bp.route("/administrations/health", methods=["GET"])
def health():
    return {"status": "administrations blueprint working"}
