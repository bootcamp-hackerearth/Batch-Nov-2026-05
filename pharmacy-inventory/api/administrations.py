
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, jsonify

from bedside import BedsideVerifier


administrations_bp = Blueprint("administrations", __name__)


@administrations_bp.route("/administrations/verify", methods=["POST"])
def verify_administration():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    order_id = data.get("order_id")
    patient_id = data.get("patient_wristband_id")
    barcode = data.get("scanned_barcode")
    dose = data.get("dose")
    route = data.get("route")
    actor_id = data.get("actor_id")
    batch_id = data.get("batch_id")

    required_fields = {
    "order_id": order_id,
    "patient_wristband_id": patient_id,
    "scanned_barcode": barcode,
    "dose": dose,
    "route": route,
    "actor_id": actor_id
}

    missing_fields = [
        field for field, value in required_fields.items()
        if value is None or (isinstance(value, str) and not value.strip())
    ]

    if missing_fields:
        return jsonify({
            "error": f"Required fields missing: {', '.join(missing_fields)}"
        }), 400

    try:
        scanned_dose = Decimal(str(dose))

        if not scanned_dose.is_finite() or scanned_dose <= 0:
            raise InvalidOperation

    except (InvalidOperation, TypeError, ValueError):
        return jsonify({"error": "Dose must be a positive number"}), 422

    result = BedsideVerifier.verify_and_administer(
        order_id=order_id,
        patient_id=patient_id,
        barcode=barcode,
        dose=scanned_dose,
        route=route,
        actor_id=actor_id,
        requested_batch_id=batch_id
    )

    status_code = result.pop("status_code")
    return jsonify(result), status_code


@administrations_bp.route("/administrations/health", methods=["GET"])
def health():
    return {"status": "administrations blueprint working"}
