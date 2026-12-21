
from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from catalogue.services import ProductCatalog

from database_storage import (
    load_all_data,
    database_transaction,
    save_product_data,
    delete_product_data
)


product_bp = Blueprint(
    "products",
    __name__,
    url_prefix="/api/products"
)


def get_catalog_data():
    data = load_all_data()
    catalog = ProductCatalog(data)
    return data, catalog


def save_product(product, data):
    with database_transaction() as session:
        save_product_data(
            product,
            data["barcode_mappings"],
            session
        )


@product_bp.route("/health", methods=["GET"])
def product_health():
    return jsonify({
        "status": "success",
        "message": "Product API is working"
    }), 200


# GET all products
@product_bp.route("", methods=["GET"])
def get_all_products():
    data, catalog = get_catalog_data()

    form = request.args.get("form")
    controlled_only = (
        request.args.get("controlled_only", "false").lower() == "true"
    )

    result = catalog.list_products(
        form=form,
        controlled_only=controlled_only
    )

    return jsonify(result), result["status_code"]


# GET product by ID
@product_bp.route("/<product_id>", methods=["GET"])
def get_product_by_id(product_id):
    data, catalog = get_catalog_data()

    result = catalog.get_product(product_id)

    return jsonify(result), result["status_code"]


# CREATE product
@product_bp.route("", methods=["POST"])
def create_new_product():
    data, catalog = get_catalog_data()

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "JSON object required"
        }), 400

    result = catalog.create_product(
        product_id=payload.get("product_id"),
        name=payload.get("name"),
        form=payload.get("form"),
        strength=payload.get("strength"),
        standard_unit=payload.get("standard_unit"),
        controlled_schedule=payload.get("controlled_schedule"),
        barcodes=payload.get("barcodes")
    )

    if result["status_code"] == 201:
        save_product(result["product"], data)

    return jsonify(result), result["status_code"]


# UPDATE product

# UPDATE product
@product_bp.route("/<product_id>", methods=["PUT"])
def update_existing_product(product_id):
    data, catalog = get_catalog_data()

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "JSON object required"
        }), 400

    payload.pop("product_id", None)

    result = catalog.update_product(
        product_id,
        **payload
    )

    if result["status_code"] == 200:
        save_product(result["product"], data)

    return jsonify(result), result["status_code"]



# DELETE product
@product_bp.route("/<product_id>", methods=["DELETE"])
def delete_existing_product(product_id):
    data, catalog = get_catalog_data()

    result = catalog.delete_product(product_id)

    if result["status_code"] != 200:
        return jsonify(result), result["status_code"]

    try:
        with database_transaction() as session:
            deleted = delete_product_data(product_id, session)

        if not deleted:
            return jsonify({
                "status_code": 404,
                "result": "error",
                "error": "product not found"
            }), 404

    except IntegrityError:
        return jsonify({
            "status_code": 409,
            "result": "error",
            "error": (
                "Product cannot be deleted because it is referenced "
                "by existing inventory or transaction records"
            )
        }), 409

    return jsonify(result), 200


# ADD barcode
@product_bp.route("/<product_id>/barcodes", methods=["POST"])
def add_product_barcode(product_id):
    data, catalog = get_catalog_data()

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "JSON object required"
        }), 400

    result = catalog.add_barcode(
        product_id,
        payload.get("barcode"),
        payload.get("symbology", "local")
    )

    if result["status_code"] == 201:
        product_result = catalog.get_product(product_id)

        save_product(
            product_result["product"],
            data
        )

    return jsonify(result), result["status_code"]


# LOOKUP product by barcode
@product_bp.route("/barcode/<barcode>", methods=["GET"])
def lookup_product_barcode(barcode):
    data, catalog = get_catalog_data()

    result = catalog.lookup_by_barcode(barcode)

    return jsonify(result), result["status_code"]
