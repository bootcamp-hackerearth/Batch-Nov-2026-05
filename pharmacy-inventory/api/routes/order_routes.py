
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from database_storage import (
    database_transaction,
    load_order_data,
    save_order_data,
)

from models.order import MedicationOrder
from models.product import Product


order_bp = Blueprint(
    "medication_orders",
    __name__,
    url_prefix="/api/medication_orders"
)


@order_bp.route("", methods=["GET"])
def get_all_orders():

    orders = load_order_data()

    return jsonify({
        "status_code": 200,
        "result": "success",
        "count": len(orders),
        "orders": orders
    }), 200


@order_bp.route("/<order_id>", methods=["GET"])
def get_order(order_id):

    orders = load_order_data()

    order = next(
        (
            item for item in orders
            if item["order_id"] == order_id
        ),
        None
    )

    if order is None:
        return jsonify({
            "status_code": 404,
            "result": "error",
            "error": "Medication order not found"
        }), 404

    return jsonify({
        "status_code": 200,
        "result": "success",
        "order": order
    }), 200


@order_bp.route("", methods=["POST"])
def create_order():

    request_data = request.get_json(silent=True)

    if not isinstance(request_data, dict):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "Request body must contain valid JSON"
        }), 400

    required_fields = [
        "order_id",
        "patient_id",
        "product_id",
        "dose",
        "unit",
        "route",
        "scheduled_time"
    ]

    missing_fields = [
        field for field in required_fields
        if request_data.get(field) is None
        or str(request_data.get(field)).strip() == ""
    ]

    if missing_fields:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "Missing required fields",
            "missing_fields": missing_fields
        }), 400

    try:
        dose = Decimal(str(request_data["dose"]))

        if not dose.is_finite() or dose <= 0:
            raise ValueError

    except (InvalidOperation, ValueError, TypeError):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "Dose must be a valid positive number"
        }), 400

    scheduled_time = request_data["scheduled_time"]

    try:
        datetime.fromisoformat(scheduled_time)
    except (ValueError, TypeError):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "scheduled_time must be a valid ISO datetime"
        }), 400

    order = {
        "order_id": str(request_data["order_id"]).strip(),
        "patient_id": str(request_data["patient_id"]).strip(),
        "product_id": str(request_data["product_id"]).strip(),
        "dose": dose,
        "unit": str(request_data["unit"]).strip(),
        "route": str(request_data["route"]).strip(),
        "scheduled_time": scheduled_time,
        "status": "active"
    }

    try:
        with database_transaction() as session:

            existing_order = session.query(
                MedicationOrder
            ).filter_by(
                order_id=order["order_id"]
            ).first()

            if existing_order:
                return jsonify({
                    "status_code": 409,
                    "result": "error",
                    "error": "Medication order ID already exists"
                }), 409

            product = session.query(Product).filter_by(
                product_id=order["product_id"]
            ).first()

            if product is None:
                return jsonify({
                    "status_code": 404,
                    "result": "error",
                    "error": "Product not found"
                }), 404

            save_order_data(order, session=session)

        return jsonify({
            "status_code": 201,
            "result": "success",
            "message": "Medication order created successfully",
            "order": {
                **order,
                "dose": float(dose)
            }
        }), 201

    except IntegrityError:
        return jsonify({
            "status_code": 409,
            "result": "error",
            "error": "Unable to create medication order due to a database constraint"
        }), 409

    except (ValueError, TypeError):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "Invalid medication order data"
        }), 400
