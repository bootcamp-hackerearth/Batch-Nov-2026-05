
import uuid
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from extensions import db
from models import Batch, Movement, ControlledLedger

batches_bp = Blueprint("batches", __name__)


@batches_bp.route("/batches/<string:batch_id>/quarantine", methods=["POST"])
def quarantine_batch(batch_id):
    try:
        batch = db.session.get(Batch, batch_id)

        if batch is None:
            return jsonify({"error": "Batch not found"}), 404

        batch.status = "quarantined"
        db.session.commit()

        return jsonify({
            "message": "Batch quarantined successfully",
            "batch_id": batch.batch_id,
            "status": batch.status
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to quarantine batch"}), 500


@batches_bp.route("/batches/<string:batch_id>/adjust", methods=["POST"])
def adjust_batch(batch_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    reason = data.get("reason")
    actor_id = data.get("actor_id")

    if not isinstance(reason, str) or not reason.strip():
        return jsonify({"error": "Adjustment reason is required"}), 400

    if not isinstance(actor_id, str) or not actor_id.strip():
        return jsonify({"error": "Actor ID is required"}), 400

    try:
        quantity = Decimal(str(data["quantity"]))
    except (KeyError, ValueError, TypeError, InvalidOperation):
        return jsonify({"error": "Invalid adjustment quantity"}), 422

    if not quantity.is_finite() or quantity == 0:
        return jsonify({"error": "Adjustment quantity must be non-zero"}), 422

    try:
        batch = db.session.get(Batch, batch_id)

        if batch is None:
            return jsonify({"error": "Batch not found"}), 404

        new_quantity = Decimal(str(batch.quantity_on_hand)) + quantity

        if new_quantity < 0:
            return jsonify({"error": "Adjustment would make stock negative"}), 422

        movement_id = str(uuid.uuid4())

        movement = Movement(
            movement_id=movement_id,
            batch_id=batch.batch_id,
            type="adjust",
            quantity=quantity,
            actor_id=actor_id.strip(),
            reason=reason.strip()
        )

        batch.quantity_on_hand = new_quantity

        if new_quantity == 0:
            batch.status = "empty"
        elif batch.status == "empty":
            batch.status = "available"

        db.session.add(movement)
        db.session.flush()

        schedule = (batch.product.controlled_schedule or "").strip().lower()

        if schedule not in ("", "none"):
            balance = db.session.query(
                db.func.coalesce(db.func.sum(Movement.quantity), 0)
            ).join(
                Batch, Movement.batch_id == Batch.batch_id
            ).filter(
                Batch.product_id == batch.product_id,
                Batch.location == batch.location
            ).scalar()

            db.session.add(ControlledLedger(
                entry_id=str(uuid.uuid4()),
                product_id=batch.product_id,
                location=batch.location,
                movement_id=movement_id,
                running_balance=Decimal(str(balance))
            ))

        db.session.commit()

        return jsonify({
            "message": "Stock adjusted successfully",
            "batch_id": batch.batch_id,
            "quantity_on_hand": str(new_quantity),
            "movement_id": movement_id
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to adjust stock"}), 500
