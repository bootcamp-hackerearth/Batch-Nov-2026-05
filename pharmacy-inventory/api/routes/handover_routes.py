
from flask import Blueprint, jsonify, request

from database_storage import (
    database_transaction,
    load_all_data,
    save_handover_data,
    save_discrepancy_data
)

from controlled.handover import ControlledDrugHandoverService


handover_bp = Blueprint(
    "handovers",
    __name__,
    url_prefix="/api/handovers"
)

handover_service = ControlledDrugHandoverService()


@handover_bp.route("", methods=["GET"])
def get_handovers():
    data = load_all_data()
    handovers = data["handovers"]

    location = request.args.get("location")

    if location:
        handovers = [
            item for item in handovers
            if item["location"].lower() == location.lower()
        ]

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "count": len(handovers),
        "handovers": handovers
    }), 200


@handover_bp.route("/<handover_id>", methods=["GET"])
def get_handover_by_id(handover_id):
    data = load_all_data()

    handover = next(
        (
            item for item in data["handovers"]
            if item["handover_id"] == handover_id
        ),
        None
    )

    if handover is None:
        return jsonify({
            "status_code": 404,
            "result": "error",
            "error": "handover not found"
        }), 404

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "handover": handover
    }), 200


@handover_bp.route("", methods=["POST"])
def create_handover():
    request_data = request.get_json(silent=True)

    if not isinstance(request_data, dict):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "JSON request body is required"
        }), 400

    location = request_data.get("location")
    counts = request_data.get("counts")
    staff_1 = request_data.get("staff_1")
    staff_2 = request_data.get("staff_2")
    at = request_data.get("at")

    if not isinstance(location, str) or not location.strip():
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "location is required"
        }), 400

    if not isinstance(counts, list):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "counts must be a list"
        }), 400

    seen_products = set()

    for count in counts:
        if not isinstance(count, dict):
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "each count must be an object"
            }), 400

        product_id = count.get("product_id")

        if not isinstance(product_id, str) or not product_id.strip():
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "product_id is required for every count"
            }), 400

        product_id = product_id.strip()
        count["product_id"] = product_id

        if product_id in seen_products:
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": f"duplicate count for product {product_id}"
            }), 400

        seen_products.add(product_id)

        counted = count.get("counted")

        if (
            isinstance(counted, bool)
            or not isinstance(counted, (int, float))
        ):
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "counted must be a number"
            }), 400

        if counted < 0:
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "counted cannot be negative"
            }), 400

        count["counted"] = float(counted)

    data = load_all_data()

    result = handover_service.shift_handover(
        data=data,
        location=location.strip(),
        counts=counts,
        staff_1=staff_1,
        staff_2=staff_2,
        at=at
    )

    if result["status_code"] != 200:
        return jsonify({
            "status_code": result["status_code"],
            "result": "error",
            "error": result["error"]
        }), result["status_code"]

    handover = data["handovers"][-1]
    discrepancies = result["discrepancies"]

    try:
        with database_transaction() as session:
            save_handover_data(handover, session=session)

            for discrepancy in discrepancies:
                save_discrepancy_data(
                    discrepancy,
                    session=session
                )

    except Exception:
        return jsonify({
            "status_code": 500,
            "result": "error",
            "error": "failed to save handover"
        }), 500

    return jsonify({
        "status_code": 201,
        "result": "success",
        "message": "shift handover recorded successfully",
        "handover": handover,
        "discrepancies": discrepancies
    }), 201
