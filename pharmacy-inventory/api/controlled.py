from flask import Blueprint, request, jsonify

from controlled.handover import ControlledDrugManager


controlled_bp = Blueprint("controlled", __name__)

controlled_manager = ControlledDrugManager()


@controlled_bp.route("/controlled/handover", methods=["POST"])
def controlled_handover():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required"
        }), 400

    result, status_code = controlled_manager.shift_handover(
        location=data.get("location"),
        counts=data.get("counts"),
        staff_1=data.get("staff_1"),
        staff_2=data.get("staff_2")
    )

    return jsonify(result), status_code