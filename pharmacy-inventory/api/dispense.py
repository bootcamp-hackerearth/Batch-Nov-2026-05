
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, jsonify
from extensions import db
from models import Product, Batch, MedicationOrder, Movement, ControlledLedger

dispense_bp = Blueprint("dispense", __name__)


@dispense_bp.route("/dispense", methods=["POST"])
def dispense_medication_api():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    order_id = data.get("order_id")
    actor_id = data.get("actor_id")

    if not isinstance(order_id, str) or not order_id.strip():
        return jsonify({"error": "Order ID is required"}), 400

    if not isinstance(actor_id, str) or not actor_id.strip():
        return jsonify({"error": "Actor ID is required"}), 400

    if "quantity" not in data or data["quantity"] is None:
        return jsonify({"error": "Quantity is required"}), 400

    try:
        quantity = Decimal(str(data["quantity"]))
    except (InvalidOperation, TypeError, ValueError):
        return jsonify({"error": "Invalid quantity"}), 422

    if not quantity.is_finite() or quantity <= 0:
        return jsonify({"error": "Quantity must be positive"}), 422

    try:
        order = db.session.get(MedicationOrder, order_id.strip())

        if order is None:
            return jsonify({"error": "Medication order not found"}), 404

        if order.status != "active":
            return jsonify({"error": "Medication order is not active"}), 409

        product = db.session.get(Product, order.product_id)

        if product is None:
            return jsonify({"error": "Product not found"}), 404

        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        batches = db.session.query(Batch).filter(
            Batch.product_id == order.product_id,
            Batch.status.in_(["available", "near_expiry"]),
            Batch.quantity_on_hand > 0,
            Batch.expiry_date > today
        ).order_by(
            Batch.expiry_date.asc(),
            Batch.received_at.asc()
        ).with_for_update().all()

        total_available = sum(
            (Decimal(str(batch.quantity_on_hand)) for batch in batches),
            Decimal("0")
        )

        if total_available < quantity:
            db.session.rollback()
            return jsonify({"error": "Not enough available stock"}), 409

        schedule = (product.controlled_schedule or "").strip().lower()
        is_controlled = schedule not in ("", "none")

        remaining = quantity
        movements_created = []
        ledger_balances = {}

        for batch in batches:
            if remaining <= 0:
                break

            batch_quantity = Decimal(str(batch.quantity_on_hand))
            take_quantity = min(batch_quantity, remaining)

            batch.quantity_on_hand = batch_quantity - take_quantity

            if batch.quantity_on_hand == 0:
                batch.status = "empty"

            location = batch.location

            # Get the existing balance before inserting the new movement.
            if is_controlled and location not in ledger_balances:
                balance = db.session.query(
                    db.func.coalesce(
                        db.func.sum(Movement.quantity), 0
                    )
                ).join(
                    Batch, Movement.batch_id == Batch.batch_id
                ).filter(
                    Batch.product_id == product.product_id,
                    Batch.location == location
                ).scalar()

                ledger_balances[location] = Decimal(str(balance))

            movement_id = str(uuid.uuid4())
            signed_quantity = -take_quantity

            movement = Movement(
                movement_id=movement_id,
                batch_id=batch.batch_id,
                type="dispense",
                quantity=signed_quantity,
                order_id=order.order_id,
                actor_id=actor_id.strip()
            )

            db.session.add(movement)
            db.session.flush()

            movements_created.append({
                "movement_id": movement_id,
                "batch_id": batch.batch_id,
                "quantity": str(signed_quantity)
            })

            if is_controlled:
                new_balance = ledger_balances[location] + signed_quantity
                ledger_balances[location] = new_balance

                ledger_entry = ControlledLedger(
                    entry_id=str(uuid.uuid4()),
                    product_id=product.product_id,
                    location=location,
                    movement_id=movement_id,
                    running_balance=new_balance
                )

                db.session.add(ledger_entry)

            remaining -= take_quantity

        db.session.commit()

        return jsonify({
            "message": "Medicine dispensed successfully",
            "order_id": order.order_id,
            "quantity_dispensed": str(quantity),
            "movements": movements_created
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Dispensing could not be processed"}), 500
