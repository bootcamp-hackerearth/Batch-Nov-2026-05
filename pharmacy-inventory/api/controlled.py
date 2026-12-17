import uuid
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, jsonify
from extensions import db
from models import Product, Batch, Movement, ControlledHandover, DiscrepancyCase

controlled_bp = Blueprint("controlled", __name__)


@controlled_bp.route("/controlled/handover", methods=["POST"])
def controlled_handover():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    location = data.get("location")
    staff_1 = data.get("staff_1")
    staff_2 = data.get("staff_2")
    counts = data.get("counts")

    if not isinstance(location, str) or not location.strip():
        return jsonify({"error": "Location is required"}), 422

    if not isinstance(staff_1, str) or not staff_1.strip():
        return jsonify({"error": "First staff ID is required"}), 422

    if not isinstance(staff_2, str) or not staff_2.strip():
        return jsonify({"error": "Second staff ID is required"}), 422

    if staff_1.strip() == staff_2.strip():
        return jsonify({"error": "Two different staff members are required"}), 422

    if not isinstance(counts, list) or not counts:
        return jsonify({"error": "At least one stock count is required"}), 422

    try:
        prepared = []
        seen_products = set()

        for item in counts:
            if not isinstance(item, dict):
                return jsonify({"error": "Each count must be an object"}), 422

            product_id = item.get("product_id")

            if not isinstance(product_id, str) or not product_id.strip():
                return jsonify({"error": "Product ID is required"}), 422

            product_id = product_id.strip()

            if product_id in seen_products:
                return jsonify({"error": "Duplicate product in counts"}), 422

            seen_products.add(product_id)

            product = db.session.get(Product, product_id)

            if product is None:
                return jsonify({"error": f"Product {product_id} not found"}), 404

            schedule = (product.controlled_schedule or "").strip().lower()
            if schedule in ("", "none"):
                return jsonify({
                    "error": f"Product {product_id} is not controlled"
                }), 422

            try:
                counted = Decimal(str(item.get("counted")))
            except (InvalidOperation, TypeError, ValueError):
                return jsonify({"error": "Invalid counted quantity"}), 422

            if not counted.is_finite() or counted < 0:
                return jsonify({
                    "error": "Counted quantity cannot be negative"
                }), 422

            balance = db.session.query(
            db.func.coalesce(db.func.sum(Movement.quantity), 0)
            ).join(
            Batch, Movement.batch_id == Batch.batch_id
            ).filter(
            Batch.product_id == product_id,
            Batch.location == location.strip()
            ).scalar()

            expected = Decimal(str(balance))

            prepared.append({
                "product_id": product_id,
                "expected": expected,
                "counted": counted,
                "variance": counted - expected
            })

        results = []

        for item in prepared:
            db.session.add(ControlledHandover(
                handover_id=str(uuid.uuid4()),
                product_id=item["product_id"],
                location=location.strip(),
                staff_1=staff_1.strip(),
                staff_2=staff_2.strip(),
                expected=item["expected"],
                counted=item["counted"],
                variance=item["variance"]
            ))

            if item["variance"] != 0:
                db.session.add(DiscrepancyCase(
                    case_id=str(uuid.uuid4()),
                    product_id=item["product_id"],
                    location=location.strip(),
                    expected=item["expected"],
                    counted=item["counted"],
                    status="open"
                ))

            results.append({
                "product_id": item["product_id"],
                "expected": str(item["expected"]),
                "counted": str(item["counted"]),
                "variance": str(item["variance"]),
                "discrepancy_opened": item["variance"] != 0
            })

        db.session.commit()

        return jsonify({
            "message": "Controlled-drug handover recorded",
            "location": location.strip(),
            "staff_1": staff_1.strip(),
            "staff_2": staff_2.strip(),
            "results": results
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Handover could not be processed"}), 500