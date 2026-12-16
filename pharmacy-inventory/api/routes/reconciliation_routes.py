
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Blueprint, jsonify, request

from database_storage import (
    database_transaction,
    load_all_data,
    save_discrepancy_data
)

from reports.reconciliation import ReconciliationService
from controlled.ledger import ControlledDrugLedger


reconciliation_bp = Blueprint(
    "reconciliation",
    __name__,
    url_prefix="/api/reconciliation"
)

reconciliation_service = ReconciliationService()
ledger_service = ControlledDrugLedger()

TIMEZONE = ZoneInfo("Asia/Kolkata")


def prepare_ledger_data(data):
    latest_balances = {}

    for entry in data["ledger"]:
        key = (
            entry["product_id"],
            entry["location"]
        )

        latest_balances[key] = entry["running_balance"]

    ledger_data = []

    for (product_id, location), balance in latest_balances.items():
        product = ledger_service.find_product(
            data,
            product_id
        )

        ledger_data.append({
            "product_id": product_id,
            "location": location,
            "ledger": balance,
            "is_controlled": ledger_service.is_controlled(product)
        })

    return ledger_data


@reconciliation_bp.route("", methods=["POST"])
def create_reconciliation():

    request_data = request.get_json(silent=True)

    if not isinstance(request_data, dict):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "JSON request body is required"
        }), 400

    physical_counts = request_data.get("physical_counts")

    if not isinstance(physical_counts, list):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "physical_counts must be a list"
        }), 400

    if not physical_counts:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "physical_counts cannot be empty"
        }), 400

    seen_items = set()

    for item in physical_counts:

        if not isinstance(item, dict):
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "each physical count must be an object"
            }), 400

        product_id = item.get("product_id")
        location = item.get("location")
        counted = item.get("counted")

        if not isinstance(product_id, str) or not product_id.strip():
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "product_id is required"
            }), 400

        if not isinstance(location, str) or not location.strip():
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "location is required"
            }), 400

        if (
            isinstance(counted, bool)
            or not isinstance(counted, (int, float))
        ):
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "counted must be a number"
            }), 400

        if counted < 0:
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "counted cannot be negative"
            }), 400

        product_id = product_id.strip()
        location = location.strip()

        key = (product_id, location)

        if key in seen_items:
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "duplicate physical count for product and location"
            }), 400

        seen_items.add(key)

        item["product_id"] = product_id
        item["location"] = location
        item["counted"] = float(counted)

    data = load_all_data()

    ledger_data = prepare_ledger_data(data)

    if not ledger_data:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "no ledger records available for reconciliation"
        }), 400

    valid_pairs = {
        (item["product_id"], item["location"])
        for item in ledger_data
    }

    for item in physical_counts:
        if (item["product_id"], item["location"]) not in valid_pairs:
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": (
                    "no ledger balance found for "
                    f"{item['product_id']} at {item['location']}"
                )
            }), 400

    report, discrepancies = (
        reconciliation_service.reconciliation_report(
            ledger_data,
            physical_counts
        )
    )

    timestamp = datetime.now(TIMEZONE).isoformat()

    for discrepancy in discrepancies:
        discrepancy["case_id"] = str(uuid.uuid4())
        discrepancy["expected"] = discrepancy.pop("ledger")
        discrepancy["opened_at"] = timestamp
        discrepancy["staff_1"] = None
        discrepancy["staff_2"] = None

    try:
        with database_transaction() as session:
            for discrepancy in discrepancies:
                save_discrepancy_data(
                    discrepancy,
                    session=session
                )

    except Exception:
        return jsonify({
            "status_code": 500,
            "result": "error",
            "error": "failed to save reconciliation discrepancies"
        }), 500

    return jsonify({
        "status_code": 200,
        "result": "success",
        "message": "stock reconciliation completed",
        "report_count": len(report),
        "discrepancy_count": len(discrepancies),
        "report": report,
        "discrepancies": discrepancies
    }), 200

@reconciliation_bp.route("/discrepancies", methods=["GET"])
def get_discrepancies():

    data = load_all_data()

    discrepancies = data.get("discrepancies", [])

    status = request.args.get("status")
    product_id = request.args.get("product_id")
    location = request.args.get("location")

    if status:
        discrepancies = [
            item for item in discrepancies
            if item["status"].lower() == status.lower()
        ]

    if product_id:
        discrepancies = [
            item for item in discrepancies
            if item["product_id"] == product_id
        ]

    if location:
        discrepancies = [
            item for item in discrepancies
            if item["location"] == location
        ]

    return jsonify({
        "status_code": 200,
        "result": "success",
        "count": len(discrepancies),
        "discrepancies": discrepancies
    }), 200


@reconciliation_bp.route("/discrepancies/<case_id>", methods=["GET"])
def get_discrepancy(case_id):

    data = load_all_data()

    for discrepancy in data.get("discrepancies", []):

        if discrepancy["case_id"] == case_id:
            return jsonify({
                "status_code": 200,
                "result": "success",
                "discrepancy": discrepancy
            }), 200

    return jsonify({
        "status_code": 404,
        "result": "error",
        "error": "discrepancy not found"
    }), 404
