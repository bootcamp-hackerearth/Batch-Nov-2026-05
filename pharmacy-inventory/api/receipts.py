
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, jsonify
from extensions import db
from models import Product, Batch, Movement, ControlledLedger

receipts_bp = Blueprint("receipts", __name__)


@receipts_bp.route("/receipts", methods=["POST"])
def create_receipt():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    required_text = ["product_id", "lot_number", "expiry_date", "location"]

    if any(
        not isinstance(data.get(field), str) or not data[field].strip()
        for field in required_text
    ):
        return jsonify({"error": "All fields are required"}), 400

    if "quantity" not in data or data["quantity"] is None:
        return jsonify({"error": "Quantity is required"}), 400

    try:
        expiry_date = date.fromisoformat(data["expiry_date"])
        quantity = Decimal(str(data["quantity"]))
    except (ValueError, InvalidOperation, TypeError):
        return jsonify({"error": "Invalid expiry date or quantity"}), 422

    if not quantity.is_finite() or quantity <= 0:
        return jsonify({"error": "Quantity must be positive"}), 422

    if expiry_date < date.today():
        return jsonify({"error": "Expiry date cannot be in the past"}), 422

    product = db.session.get(Product, data["product_id"])

    if product is None:
        return jsonify({"error": "Product does not exist"}), 404

    try:
        batch_id = str(uuid.uuid4())
        movement_id = str(uuid.uuid4())
        location = data["location"].strip()

        batch = Batch(
            batch_id=batch_id,
            product_id=product.product_id,
            lot_number=data["lot_number"].strip(),
            expiry_date=expiry_date,
            quantity_on_hand=quantity,
            location=location,
            status="available"
        )

        db.session.add(batch)
        db.session.flush()

        movement = Movement(
            movement_id=movement_id,
            batch_id=batch_id,
            type="receive",
            quantity=quantity,
            actor_id="system"
        )

        db.session.add(movement)
        db.session.flush()

        schedule = (product.controlled_schedule or "").strip().lower()

        if schedule not in ("", "none"):
            balance = db.session.query(
                db.func.coalesce(db.func.sum(Movement.quantity), 0)
            ).join(
                Batch, Movement.batch_id == Batch.batch_id
            ).filter(
                Batch.product_id == product.product_id,
                Batch.location == location
            ).scalar()

            new_balance = Decimal(str(balance))

            ledger_entry = ControlledLedger(
                entry_id=str(uuid.uuid4()),
                product_id=product.product_id,
                location=location,
                movement_id=movement_id,
                running_balance=new_balance
            )

            db.session.add(ledger_entry)

        db.session.commit()

        return jsonify({"batch_id": batch_id}), 201

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Receipt could not be processed"}), 500
