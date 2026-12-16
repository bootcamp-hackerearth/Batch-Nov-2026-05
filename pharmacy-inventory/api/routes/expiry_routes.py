
from datetime import date

from flask import Blueprint, request

from database_storage import (
    database_transaction,
    save_batch_data
)

from models.batch import Batch
from expiry.job import ExpiryManagementService


expiry_bp = Blueprint(
    "expiry",
    __name__,
    url_prefix="/api/expiry"
)

service = ExpiryManagementService()


def build_batch_data(batch):
    return {
        "batch_id": batch.batch_id,
        "product_id": batch.product_id,
        "lot_number": batch.lot_number,
        "expiry_date": batch.expiry_date,
        "quantity_on_hand": batch.quantity_on_hand,
        "location": batch.location,
        "status": batch.status,
        "received_at": batch.received_at,
        "note": batch.note or ""
    }


def validate_near_expiry_days(value):
    if isinstance(value, bool) or not isinstance(value, int):
        return False

    return value >= 0


@expiry_bp.route("/run", methods=["POST"])
def run_expiry():

    payload = request.get_json(silent=True) or {}

    if not isinstance(payload, dict):
        return {
            "status": "error",
            "message": "Request body must be a JSON object."
        }, 400

    near_expiry_days = payload.get("near_expiry_days", 30)
    today = payload.get("today")

    if not validate_near_expiry_days(near_expiry_days):
        return {
            "status": "error",
            "message": "near_expiry_days must be a non-negative integer."
        }, 400

    if today is not None:
        if not isinstance(today, str):
            return {
                "status": "error",
                "message": "today must use YYYY-MM-DD format."
            }, 400

        try:
            date.fromisoformat(today)
        except ValueError:
            return {
                "status": "error",
                "message": "Invalid date. Use YYYY-MM-DD format."
            }, 400

    with database_transaction() as session:

        batch_records = session.query(Batch).with_for_update().all()

        data = {
            "batches": [
                build_batch_data(batch)
                for batch in batch_records
            ]
        }

        result = service.run_expiry_job(
            data=data,
            today=today,
            near_expiry_days=near_expiry_days
        )

        if result["status_code"] != 200:
            return {
                "status": "error",
                "message": result.get("error", "Expiry job failed.")
            }, result["status_code"]

        original_statuses = {
            batch.batch_id: batch.status
            for batch in batch_records
        }

        for batch_data in data["batches"]:

            batch_id = batch_data["batch_id"]

            if batch_data["status"] != original_statuses[batch_id]:

                matching_batch = next(
                    batch for batch in batch_records
                    if batch.batch_id == batch_id
                )

                save_batch_data(
                    batch_data,
                    session=session
                )

    return {
        "status": "success",
        "message": "Expiry management job completed successfully.",
        "run_date": result["run_date"],
        "timezone": result["timezone"],
        "scheduled_time": result["scheduled_time"],
        "quarantined": result["quarantined"],
        "near_expiry": result["near_expiry"],
        "warnings": result["warnings"]
    }, 200


@expiry_bp.route("/warnings", methods=["GET"])
def get_expiry_warnings():

    today = request.args.get("today")
    near_expiry_days = request.args.get("near_expiry_days", default="30")

    try:
        near_expiry_days = int(near_expiry_days)

        if near_expiry_days < 0:
            raise ValueError

    except (ValueError, TypeError):
        return {
            "status": "error",
            "message": "near_expiry_days must be a non-negative integer."
        }, 400

    if today is not None:
        try:
            date.fromisoformat(today)
        except ValueError:
            return {
                "status": "error",
                "message": "Invalid date. Use YYYY-MM-DD format."
            }, 400

    with database_transaction() as session:

        batch_records = session.query(Batch).all()

        data = {
            "batches": [
                build_batch_data(batch)
                for batch in batch_records
            ]
        }

        warnings = service.get_near_expiry_warnings(
            data=data,
            today=today,
            near_expiry_days=near_expiry_days
        )

    return {
        "status": "success",
        "count": len(warnings),
        "warnings": warnings
    }, 200
