
from flask import Blueprint, jsonify, request

from stock.batches import StockManager

batches_bp = Blueprint("batches", __name__)


@batches_bp.route("/batches", methods=["GET"])
def view_batches():
    return jsonify(StockManager.view_batches()), 200


@batches_bp.route("/batches/<string:batch_id>/quarantine", methods=["POST"])
def quarantine_batch(batch_id):
    result = StockManager.quarantine_batch(batch_id)

    if result["status_code"] != 200:
        return jsonify({"error": result["error"]}), result["status_code"]

    batch = result["batch"]

    return jsonify({
        "message": "Batch quarantined successfully",
        "batch_id": batch.batch_id,
        "status": batch.status
    }), 200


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

    if "quantity" not in data:
        return jsonify({"error": "Adjustment quantity is required"}), 422

    result = StockManager.adjust_batch(
        batch_id,
        data["quantity"],
        actor_id,
        reason
    )

    if result["status_code"] != 200:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify({
        "message": "Stock adjusted successfully",
        "batch_id": result["batch"].batch_id,
        "quantity_on_hand": str(result["batch"].quantity_on_hand),
        "movement_id": result["movement"].movement_id
    }), 200
