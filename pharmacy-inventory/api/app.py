"""
Section 14: Flask REST API (HC-CP-05)

Exposes:
  - POST /api/v1/receipts
  - POST /api/v1/dispense
"""

from flask import Flask, jsonify, request

from service import PharmacyService
from stock.batches import batches
from stock.movements import movements
from storage import open_data


def create_app(data=None) -> Flask:
    app = Flask(__name__)
    if data is None:
        data = open_data(batches, movements)
    service = PharmacyService(data)
    app.config["PHARMACY_SERVICE"] = service

    @app.post("/api/v1/receipts")
    def post_receipt():
        payload = request.get_json(silent=True) or {}
        required = ("product_id", "lot_number", "expiry_date", "quantity", "location")
        missing = [k for k in required if k not in payload]
        if missing:
            return jsonify({"error": f"missing fields: {', '.join(missing)}"}), 400

        try:
            batch = service.receive_stock(
                product_id=payload["product_id"],
                lot_number=payload["lot_number"],
                expiry_date=payload["expiry_date"],
                quantity=payload["quantity"],
                location=payload["location"],
                actor_id=payload.get("actor_id", "api"),
            )
            return jsonify({"batch_id": batch["batch_id"]}), 201
        except ValueError as err:
            msg = str(err)
            if "expiry in the past" in msg:
                return jsonify({"error": msg}), 422
            if "does not exist" in msg:
                return jsonify({"error": msg}), 404
            return jsonify({"error": msg}), 400

    @app.post("/api/v1/dispense")
    def post_dispense():
        payload = request.get_json(silent=True) or {}
        if "order_id" not in payload or "quantity" not in payload:
            return jsonify({"error": "missing order_id or quantity"}), 400

        try:
            new_movements = service.dispense(
                order_id=payload["order_id"],
                quantity=payload["quantity"],
                actor_id=payload.get("actor_id", "api"),
            )
            first = new_movements[0]
            return jsonify({
                "batch_id": first["batch_id"],
                "movement_id": first["movement_id"],
            }), 201
        except ValueError as err:
            msg = str(err)
            lowered = msg.lower()
            if "not active" in lowered or "not found" in lowered:
                return jsonify({"error": "order not active"}), 409
            if "not enough available stock" in lowered:
                return jsonify({"error": "no available batch"}), 409
            return jsonify({"error": msg}), 400

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
