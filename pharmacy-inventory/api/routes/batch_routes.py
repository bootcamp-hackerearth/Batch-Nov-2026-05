
from flask import Blueprint, jsonify, request

from stock.batches import BatchManager
from stock.movements import StockMovementManager
from stock.receipts import StockReceiptService
from controlled.ledger import ControlledDrugLedger

from database_storage import (
    load_all_data,
    database_transaction,
    save_batch_data,
    save_movement_data,
    save_ledger_data
)


batch_bp = Blueprint(
    "batches",
    __name__,
    url_prefix="/api/batches"
)


def get_batch_data():
    return load_all_data()


# GET all batches with optional filters
@batch_bp.route("", methods=["GET"])
def get_all_batches():

    data = get_batch_data()
    batches = data["batches"]

    product_id = request.args.get("product_id")
    location = request.args.get("location")

    if product_id:
        batches = [
            batch for batch in batches
            if batch["product_id"].lower() == product_id.lower()
        ]

    if location:
        batches = [
            batch for batch in batches
            if batch["location"].lower() == location.lower()
        ]

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "count": len(batches),
        "batches": batches
    }), 200


# GET batch by ID
@batch_bp.route("/<batch_id>", methods=["GET"])
def get_batch_by_id(batch_id):

    data = get_batch_data()

    batch = next(
        (
            item for item in data["batches"]
            if item["batch_id"] == batch_id
        ),
        None
    )

    if batch is None:
        return jsonify({
            "status_code": 404,
            "result": "error",
            "error": "batch not found"
        }), 404

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "batch": batch
    }), 200

# GET movement history for a batch
@batch_bp.route("/<batch_id>/movements", methods=["GET"])
def get_batch_movements(batch_id):

    data = get_batch_data()

    batch = next(
        (
            item for item in data["batches"]
            if item["batch_id"] == batch_id
        ),
        None
    )

    if batch is None:
        return jsonify({
            "status_code": 404,
            "result": "error",
            "error": "batch not found"
        }), 404

    movements = [
        movement for movement in data["movements"]
        if movement["batch_id"] == batch_id
    ]

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "batch_id": batch_id,
        "count": len(movements),
        "movements": movements
    }), 200


# RECEIVE stock
@batch_bp.route("/receive", methods=["POST"])
def receive_stock():

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "JSON object required"
        }), 400

    required_fields = [
        "product_id",
        "lot_number",
        "expiry_date",
        "quantity_on_hand",
        "location"
    ]

    for field in required_fields:
        if field not in payload or payload[field] is None:
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": f"{field} is required"
            }), 400

    quantity = payload["quantity_on_hand"]

    if isinstance(quantity, bool) or not isinstance(quantity, int):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "quantity_on_hand must be an integer"
        }), 400

    if quantity <= 0:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "quantity must be greater than zero"
        }), 400

    data = get_batch_data()

    batch_manager = BatchManager(data["batches"])

    movement_manager = StockMovementManager(
        data["batches"],
        data["movements"]
    )

    ledger_service = ControlledDrugLedger()

    receipt_service = StockReceiptService(
        batch_manager,
        movement_manager,
        ledger_service
    )

    try:
        previous_ledger_count = len(data["ledger"])

        batch = receipt_service.receive_stock(
            data,
            payload["product_id"],
            payload["lot_number"],
            payload["expiry_date"],
            quantity,
            payload["location"]
        )

        movement = data["movements"][-1]

        new_ledger_entries = data["ledger"][previous_ledger_count:]

        with database_transaction() as session:

            save_batch_data(batch, session)

            save_movement_data(movement, session)

            for entry in new_ledger_entries:
                save_ledger_data(entry, session)

        return jsonify({
            "status_code": 201,
            "result": "created",
            "batch": batch,
            "movement": movement
        }), 201

    except ValueError as error:

        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": str(error)
        }), 400
