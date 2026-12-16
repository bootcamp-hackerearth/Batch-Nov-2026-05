
from flask import Blueprint, jsonify, request

from database_storage import load_all_data


movement_bp = Blueprint(
    "movements",
    __name__,
    url_prefix="/api/movements"
)



@movement_bp.route("", methods=["GET"])
def get_movements():

    data = load_all_data()
    movements = data["movements"]

    product_id = request.args.get("product_id")
    batch_id = request.args.get("batch_id")
    movement_type = request.args.get("type")

    if product_id:
        movements = [
            movement for movement in movements
            if movement["product_id"] == product_id
        ]

    if batch_id:
        movements = [
            movement for movement in movements
            if movement["batch_id"] == batch_id
        ]

    if movement_type:
        movements = [
            movement for movement in movements
            if movement["type"].lower() == movement_type.lower()
        ]

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "count": len(movements),
        "movements": movements
    }), 200

@movement_bp.route("/<movement_id>", methods=["GET"])
def get_movement_by_id(movement_id):

    data = load_all_data()
    movements = data["movements"]

    movement = next(
        (
            item for item in movements
            if item["movement_id"] == movement_id
        ),
        None
    )

    if movement is None:
        return jsonify({
            "status_code": 404,
            "result": "error",
            "error": "movement not found"
        }), 404

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "movement": movement
    }), 200
