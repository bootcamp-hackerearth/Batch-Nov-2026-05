from flask import Blueprint
from database_storage import load_product_data

barcode_bp = Blueprint(
    "product_barcodes",
    __name__,
    url_prefix="/api/product_barcodes"
)


@barcode_bp.route("", methods=["GET"])
def get_all_product_barcodes():

    data = load_product_data()
    barcodes = data["barcode_mappings"]

    return {
        "status": "success",
        "count": len(barcodes),
        "barcodes": barcodes
    }, 200
