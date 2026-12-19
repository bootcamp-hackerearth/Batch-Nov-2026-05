import uuid
from decimal import Decimal, InvalidOperation

from extensions import db
from models import (
    Product,
    ControlledHandover,
    DiscrepancyCase
)
from controlled.ledger import is_controlled, get_ledger_balance


class ControlledDrugManager:

    def shift_handover(self, location, counts, staff_1, staff_2):

        if not isinstance(location, str) or not location.strip():
            return {"error": "Location is required"}, 422

        if not isinstance(staff_1, str) or not staff_1.strip():
            return {"error": "First staff ID is required"}, 422

        if not isinstance(staff_2, str) or not staff_2.strip():
            return {"error": "Second staff ID is required"}, 422

        if staff_1.strip() == staff_2.strip():
            return {
                "error": "Two different staff members are required"
            }, 422

        if not isinstance(counts, list) or not counts:
            return {
                "error": "At least one stock count is required"
            }, 422

        location = location.strip()
        staff_1 = staff_1.strip()
        staff_2 = staff_2.strip()

        prepared = []
        seen_products = set()

        for item in counts:
            if not isinstance(item, dict):
                return {"error": "Each count must be an object"}, 422

            product_id = item.get("product_id")

            if not isinstance(product_id, str) or not product_id.strip():
                return {"error": "Product ID is required"}, 422

            product_id = product_id.strip()

            if product_id in seen_products:
                return {"error": "Duplicate product in counts"}, 422

            seen_products.add(product_id)

            product = db.session.get(Product, product_id)

            if product is None:
                return {
                    "error": f"Product {product_id} not found"
                }, 404

            if not is_controlled(product):
                return {
                    "error": f"Product {product_id} is not controlled"
                }, 422

            try:
                counted = Decimal(str(item.get("counted")))
            except (InvalidOperation, TypeError, ValueError):
                return {"error": "Invalid counted quantity"}, 422

            if not counted.is_finite() or counted < 0:
                return {
                    "error": "Counted quantity cannot be negative"
                }, 422

            expected = get_ledger_balance(product_id, location)
            variance = counted - expected

            prepared.append({
                "product_id": product_id,
                "expected": expected,
                "counted": counted,
                "variance": variance
            })

        results = []

        try:
            for item in prepared:
                db.session.add(
                    ControlledHandover(
                        handover_id=str(uuid.uuid4()),
                        product_id=item["product_id"],
                        location=location,
                        staff_1=staff_1,
                        staff_2=staff_2,
                        expected=item["expected"],
                        counted=item["counted"],
                        variance=item["variance"]
                    )
                )

                discrepancy_opened = item["variance"] != 0

                if discrepancy_opened:
                    db.session.add(
                        DiscrepancyCase(
                            case_id=str(uuid.uuid4()),
                            product_id=item["product_id"],
                            location=location,
                            expected=item["expected"],
                            counted=item["counted"],
                            status="open"
                        )
                    )

                results.append({
                    "product_id": item["product_id"],
                    "expected": str(item["expected"]),
                    "counted": str(item["counted"]),
                    "variance": str(item["variance"]),
                    "discrepancy_opened": discrepancy_opened
                })

            db.session.commit()

            return {
                "message": "Controlled-drug handover recorded",
                "location": location,
                "staff_1": staff_1,
                "staff_2": staff_2,
                "results": results
            }, 200

        except Exception:
            db.session.rollback()
            return {
                "error": "Handover could not be processed"
            }, 500