
from flask import Blueprint, request, jsonify

from catalogue.master import ProductMaster

products_bp = Blueprint("products", __name__)


def product_data(product):
    return ProductMaster.product_data(product)


@products_bp.route("/products", methods=["GET"])
def list_products():
    form = request.args.get("form")
    controlled_only = request.args.get("controlled_only", "false").lower()

    if controlled_only not in {"true", "false"}:
        return jsonify({"error": "Invalid controlled_only value"}), 400

    result = ProductMaster.list_products(
        form=form,
        controlled_only=controlled_only == "true",
    )

    if result["status_code"] != 200:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify([
        product_data(product)
        for product in result["products"]
    ]), 200


@products_bp.route("/products/<product_id>", methods=["GET"])
def get_product(product_id):
    result = ProductMaster.get_product(product_id)

    if result["status_code"] != 200:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify(product_data(result["product"])), 200


@products_bp.route("/products", methods=["POST"])
def create_product():
    data = request.get_json(silent=True)
    result = ProductMaster.create_product(data)

    if result["status_code"] != 201:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify(product_data(result["product"])), 201


@products_bp.route("/products/<product_id>", methods=["PUT"])
def update_product(product_id):
    data = request.get_json(silent=True)
    result = ProductMaster.update_product(product_id, data)

    if result["status_code"] != 200:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify(product_data(result["product"])), 200


@products_bp.route("/products/<product_id>", methods=["DELETE"])
def delete_product(product_id):
    result = ProductMaster.delete_product(product_id)

    if result["status_code"] != 200:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify({"message": result["message"]}), 200


@products_bp.route("/products/<product_id>/barcodes", methods=["POST"])
def add_barcode(product_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body is required"}), 400

    result = ProductMaster.add_barcode(
        product_id,
        data.get("barcode"),
        data.get("symbology", "local"),
    )

    if result["status_code"] != 201:
        return jsonify({"error": result["error"]}), result["status_code"]

    mapping = result["mapping"]

    return jsonify({
        "barcode": mapping.barcode,
        "product_id": mapping.product_id,
        "symbology": mapping.symbology,
    }), 201


@products_bp.route("/products/barcodes/<barcode>", methods=["GET"])
def lookup_by_barcode(barcode):
    result = ProductMaster.lookup_by_barcode(barcode)

    if result["status_code"] != 200:
        return jsonify({"error": result["error"]}), result["status_code"]

    return jsonify({
        "product": product_data(result["product"]),
        "mapping": {
            "barcode": result["mapping"].barcode,
            "symbology": result["mapping"].symbology,
        },
    }), 200
