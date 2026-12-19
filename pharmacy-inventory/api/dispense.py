from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, jsonify
from dispense.fefo import DispenseManager

dispense_bp = Blueprint("dispense", __name__)

dispense_manager = DispenseManager()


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

    result, status_code = dispense_manager.dispense_medication(
        order_id.strip(),
        quantity,
        actor_id.strip()
    )

    return jsonify(result), status_code