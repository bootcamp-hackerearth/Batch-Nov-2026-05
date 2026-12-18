from flask import Blueprint, request, jsonify

from extensions import db
from models import Product, ProductBarcode, Batch, MedicationOrder
from models import ControlledLedger, DiscrepancyCase, ControlledHandover

products_bp = Blueprint("products", __name__)

VALID_FORMS = {"tablet", "injection", "syrup", "other"}
VALID_SYMBOLOGIES = {"GTIN-14", "GS1-128", "local"}
VALID_SCHEDULES = {"H", "H1", "X"}


def product_data(product):
    return {
        "product_id": product.product_id,
        "name": product.name,
        "form": product.form,
        "strength": product.strength,
        "controlled_schedule": product.controlled_schedule,
        "standard_unit": product.standard_unit,
        "barcodes": [
            {
                "barcode": item.barcode,
                "symbology": item.symbology
            }
            for item in product.barcodes
        ]
    }


def validate_barcodes(barcodes):
    if not isinstance(barcodes, list) or not barcodes:
        return "At least one barcode is required"

    seen = set()

    for item in barcodes:
        if not isinstance(item, dict):
            return "Each barcode must be an object containing barcode and symbology fields"

        barcode = item.get("barcode")
        symbology = item.get("symbology")

        if not barcode:
            return "Barcode value is required"

        if not symbology:
            return "Barcode symbology is required"

        if symbology not in VALID_SYMBOLOGIES:
            return "Invalid barcode symbology"

        if barcode in seen:
            return "Duplicate barcode"

        seen.add(barcode)

        existing = db.session.get(ProductBarcode, barcode)
        if existing:
            return "Barcode already exists"

    return None


@products_bp.route("/products", methods=["GET"])
def list_products():
    products = Product.query.order_by(Product.product_id).all()
    return jsonify([product_data(product) for product in products]), 200


@products_bp.route("/products/<product_id>", methods=["GET"])
def get_product(product_id):
    product = db.session.get(Product, product_id)

    if not product:
        return jsonify({"error": "Product not found"}), 404

    return jsonify(product_data(product)), 200


@products_bp.route("/products", methods=["POST"])
def create_product():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body is required"}), 400

    required = [
        "product_id", "name", "form", "strength",
        "standard_unit", "barcodes"
    ]

    missing_fields = [
    field for field in required
    if field not in data
    or data[field] is None
    or (isinstance(data[field], str) and not data[field].strip())
]

    if missing_fields:
        return jsonify({
            "error": "Required fields missing: " + ", ".join(missing_fields)
        }), 400

    if data["form"] not in VALID_FORMS:
        return jsonify({"error": "Invalid product form"}), 400

    schedule = data.get("controlled_schedule")
    if schedule == "none":
        schedule = None

    if schedule is not None and schedule not in VALID_SCHEDULES:
        return jsonify({"error": "Invalid controlled schedule"}), 400

    if db.session.get(Product, data["product_id"]):
        return jsonify({"error": "Product already exists"}), 409

    error = validate_barcodes(data["barcodes"])
    if error:
        return jsonify({"error": error}), 409 if "exists" in error else 400

    try:
        product = Product(
            product_id=data["product_id"],
            name=data["name"],
            form=data["form"],
            strength=data["strength"],
            controlled_schedule=schedule,
            standard_unit=data["standard_unit"]
        )

        db.session.add(product)

        for item in data["barcodes"]:
            db.session.add(ProductBarcode(
                barcode=item["barcode"],
                product_id=data["product_id"],
                symbology=item["symbology"]
            ))

        db.session.commit()
        return jsonify(product_data(product)), 201

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not create product"}), 400


@products_bp.route("/products/<product_id>", methods=["PUT"])
def update_product(product_id):
    product = db.session.get(Product, product_id)

    if not product:
        return jsonify({"error": "Product not found"}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "JSON body is required"}), 400

    allowed = {
        "name", "form", "strength", "controlled_schedule",
        "standard_unit", "barcodes"
    }

    invalid_fields = set(data) - allowed

    if invalid_fields:
        return jsonify({
            "error": "Invalid fields: " + ", ".join(sorted(invalid_fields))
        }), 400

    for field in ("name", "strength", "standard_unit"):
        if field in data and (
            data[field] is None
            or not isinstance(data[field], str)
            or not data[field].strip()
        ):
            return jsonify({
                "error": f"{field} cannot be empty"
            }), 400

    if "form" in data and data["form"] not in VALID_FORMS:
        return jsonify({"error": "Invalid product form"}), 400

    if "controlled_schedule" in data:
        schedule = data["controlled_schedule"]
        if schedule == "none":
            data["controlled_schedule"] = None
        elif schedule not in VALID_SCHEDULES:
            return jsonify({"error": "Invalid controlled schedule"}), 400

    if "barcodes" in data:
        barcodes = data["barcodes"]

        if not isinstance(barcodes, list) or not barcodes:
            return jsonify({"error": "At least one barcode is required"}), 400

        seen = set()

        for item in barcodes:
            if not isinstance(item, dict):
                return jsonify({
                "error": "Each barcode must be an object containing barcode and symbology fields"
                }), 400

            barcode = item.get("barcode")
            symbology = item.get("symbology")

            if not barcode:
                return jsonify({"error": "Barcode value is required"}), 400

            if not symbology:
                return jsonify({"error": "Barcode symbology is required"}), 400

            if symbology not in VALID_SYMBOLOGIES:
                return jsonify({"error": "Invalid barcode symbology"}), 400

            if barcode in seen:
                return jsonify({"error": "Duplicate barcode"}), 400

            seen.add(barcode)

            existing = db.session.get(ProductBarcode, barcode)
            if existing and existing.product_id != product_id:
                return jsonify({"error": "Barcode already exists"}), 409

    try:
        for field in allowed - {"barcodes"}:
            if field in data:
                setattr(product, field, data[field])

        if "barcodes" in data:
            ProductBarcode.query.filter_by(product_id=product_id).delete()

            for item in data["barcodes"]:
                db.session.add(ProductBarcode(
                    barcode=item["barcode"],
                    product_id=product_id,
                    symbology=item["symbology"]
                ))

        db.session.commit()
        return jsonify(product_data(product)), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not update product"}), 400


@products_bp.route("/products/<product_id>", methods=["DELETE"])
def delete_product(product_id):
    product = db.session.get(Product, product_id)

    if not product:
        return jsonify({"error": "Product not found"}), 404

    references = [
        Batch.query.filter_by(product_id=product_id).first(),
        MedicationOrder.query.filter_by(product_id=product_id).first(),
        ControlledLedger.query.filter_by(product_id=product_id).first(),
        DiscrepancyCase.query.filter_by(product_id=product_id).first(),
        ControlledHandover.query.filter_by(product_id=product_id).first()
    ]

    if any(references):
        return jsonify({"error": "Product is in use and cannot be deleted"}), 409

    try:
        ProductBarcode.query.filter_by(product_id=product_id).delete()
        db.session.delete(product)
        db.session.commit()

        return jsonify({"message": "Product deleted successfully"}), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not delete product"}), 400