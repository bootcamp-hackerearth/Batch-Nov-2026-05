
from flask import Blueprint, request, jsonify

from stock.batches import StockManager

receipts_bp = Blueprint("receipts", __name__)


@receipts_bp.route("/receipts", methods=["POST"])
def create_receipt():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    required_fields = [
    "product_id",
    "lot_number",
    "expiry_date",
    "quantity",
    "location"
]

    missing_fields = [
        field for field in required_fields
        if field not in data
        or data[field] is None
        or (isinstance(data[field], str) and not data[field].strip())
    ]

    if missing_fields:
        return jsonify({
            "error": f"Required fields missing: {', '.join(missing_fields)}"
        }), 400

    result = StockManager.receive_stock(
        data["product_id"].strip(),
        data["lot_number"],
        data["expiry_date"],
        data["quantity"],
        data["location"]
    )

    if result["status_code"] != 201:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify({
        "batch_id": result["batch"].batch_id
    }), 201
