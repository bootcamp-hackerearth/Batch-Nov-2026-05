
from flask import Blueprint, jsonify, request
from database_storage import load_all_data

ledger_bp = Blueprint("ledger", __name__, url_prefix="/api/ledger")


@ledger_bp.route("", methods=["GET"])
def get_ledger_entries():
    data = load_all_data()
    ledger = data["ledger"]

    product_id = request.args.get("product_id")
    location = request.args.get("location")
    movement_id = request.args.get("movement_id")

    if product_id:
        ledger = [
            entry for entry in ledger
            if entry["product_id"] == product_id
        ]

    if location:
        ledger = [
            entry for entry in ledger
            if entry["location"] == location
        ]

    if movement_id:
        ledger = [
            entry for entry in ledger
            if entry["movement_id"] == movement_id
        ]

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "count": len(ledger),
        "ledger": ledger
    }), 200


@ledger_bp.route("/balance", methods=["GET"])
def get_ledger_balance():
    product_id = request.args.get("product_id")
    location = request.args.get("location")

    if not product_id or not location:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "product_id and location are required"
        }), 400

    data = load_all_data()
    ledger = data["ledger"]

    matching_entries = [
        entry for entry in ledger
        if entry["product_id"] == product_id
        and entry["location"] == location
    ]

    balance = (
        matching_entries[-1]["running_balance"]
        if matching_entries else 0
    )

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "product_id": product_id,
        "location": location,
        "running_balance": balance
    }), 200


@ledger_bp.route("/<entry_id>", methods=["GET"])
def get_ledger_entry(entry_id):
    data = load_all_data()
    ledger = data["ledger"]

    entry = next(
        (item for item in ledger if item["entry_id"] == entry_id),
        None
    )

    if entry is None:
        return jsonify({
            "status_code": 404,
            "result": "error",
            "error": "ledger entry not found"
        }), 404

    return jsonify({
        "status_code": 200,
        "result": "ok",
        "entry": entry
    }), 200
