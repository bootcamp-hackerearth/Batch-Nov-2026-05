
from flask import Blueprint

from database_storage import load_administration_data


administration_bp = Blueprint(
    "administrations",
    __name__,
    url_prefix="/api/administrations"
)


@administration_bp.route("", methods=["GET"])
def get_all_administrations():

    administrations = load_administration_data()

    return {
        "status": "success",
        "count": len(administrations),
        "administrations": administrations
    }, 200


@administration_bp.route("/<admin_id>", methods=["GET"])
def get_administration(admin_id):

    administrations = load_administration_data()

    for administration in administrations:
        if administration["admin_id"] == admin_id:
            return {
                "status": "success",
                "administration": administration
            }, 200

    return {
        "status": "error",
        "message": "Administration record not found."
    }, 404
