
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Blueprint, request

from database_storage import (
    database_transaction,
    save_administration_data,
    save_order_data
)

from models.product import Product
from models.barcode import ProductBarcode
from models.batch import Batch
from models.order import MedicationOrder

from bedside.verify import BedsideVerificationService


bedside_bp = Blueprint(
    "bedside",
    __name__,
    url_prefix="/api/bedside"
)

LOCAL_TIMEZONE = ZoneInfo("Asia/Kolkata")


def to_local_iso(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=LOCAL_TIMEZONE)
    else:
        value = value.astimezone(LOCAL_TIMEZONE)

    return value.isoformat()


@bedside_bp.route("/verify", methods=["POST"])
def verify_medication():

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return {
            "status": "error",
            "message": "Request body must contain valid JSON."
        }, 400

    required_fields = [
        "order_id",
        "scanned_patient_id",
        "scanned_barcode",
        "dose",
        "route"
    ]

    missing_fields = [
        field for field in required_fields
        if field not in payload or payload[field] is None
    ]

    if missing_fields:
        return {
            "status": "error",
            "message": "Missing required fields.",
            "missing_fields": missing_fields
        }, 400

    try:
        dose = float(payload["dose"])

        if dose <= 0:
            raise ValueError("Dose must be greater than zero.")

        if not all(
            isinstance(payload[field], str) and payload[field].strip()
            for field in [
                "order_id",
                "scanned_patient_id",
                "scanned_barcode",
                "route"
            ]
        ):
            return {
                "status": "error",
                "message": "Text fields cannot be empty."
            }, 400

        verification_time = payload.get("at")

        if verification_time is not None:
            datetime.fromisoformat(verification_time)

    except (ValueError, TypeError):
        return {
            "status": "error",
            "message": "Invalid dose or verification timestamp."
        }, 400

    order_id = payload["order_id"].strip()
    batch_id = payload.get("batch_id")

    if batch_id is not None:
        if not isinstance(batch_id, str) or not batch_id.strip():
            return {
                "status": "error",
                "message": "Invalid batch ID."
            }, 400

        batch_id = batch_id.strip()

    service = BedsideVerificationService()

    with database_transaction() as session:

        order_record = session.query(MedicationOrder).filter_by(
            order_id=order_id
        ).with_for_update().first()

        data = {
            "products": [],
            "orders": [],
            "batches": [],
            "administrations": []
        }

        if order_record:

            scheduled_time = to_local_iso(
                order_record.scheduled_time
            )

            data["orders"].append({
                "order_id": order_record.order_id,
                "patient_id": order_record.patient_id,
                "product_id": order_record.product_id,
                "dose": float(order_record.dose),
                "unit": order_record.unit,
                "route": order_record.route,
                "scheduled_time": scheduled_time,
                "status": order_record.status
            })

        products = session.query(Product).all()
        barcode_records = session.query(ProductBarcode).all()

        barcodes_by_product = {}

        for barcode_record in barcode_records:
            barcodes_by_product.setdefault(
                barcode_record.product_id, []
            ).append(barcode_record.barcode)

        for product in products:
            data["products"].append({
                "product_id": product.product_id,
                "name": product.name,
                "form": product.form,
                "strength": product.strength,
                "standard_unit": product.standard_unit,
                "controlled_schedule": product.controlled_schedule,
                "barcodes": barcodes_by_product.get(
                    product.product_id, []
                )
            })

        batch_record = None

        if batch_id:
            batch_record = session.query(Batch).filter_by(
                batch_id=batch_id
            ).with_for_update().first()

            if batch_record:
                data["batches"].append({
                    "batch_id": batch_record.batch_id,
                    "product_id": batch_record.product_id,
                    "lot_number": batch_record.lot_number,
                    "expiry_date": batch_record.expiry_date,
                    "quantity_on_hand": batch_record.quantity_on_hand,
                    "location": batch_record.location,
                    "status": batch_record.status,
                    "received_at": batch_record.received_at,
                    "note": batch_record.note or ""
                })

        result = service.verify_and_administer(
            data=data,
            order_id=order_id,
            scanned_patient_id=payload["scanned_patient_id"].strip(),
            scanned_barcode=payload["scanned_barcode"].strip(),
            dose=dose,
            route=payload["route"].strip(),
            at=verification_time,
            batch_id=batch_id
        )

        administration = data["administrations"][-1]

        # An administration must reference an existing order.
        # An invalid batch ID cannot be stored because batch_id
        # is a foreign key, so store NULL for that invalid reference.
        if order_record:

            administration_to_save = administration.copy()

            if batch_id and batch_record is None:
                administration_to_save["batch_id"] = None

            save_administration_data(
                administration_to_save,
                session=session
            )

            if result["result"] == "administered":

                updated_order = data["orders"][0]

                save_order_data(
                    updated_order,
                    session=session
                )

    if result["result"] == "administered":
        return {
            "status": "success",
            "message": "Medication verified and administered successfully.",
            "order_id": order_id,
            "admin_id": result["admin_id"],
            "result": result["result"]
        }, 200

    return {
        "status": "blocked",
        "message": "Medication administration blocked.",
        "order_id": order_id,
        "admin_id": result["admin_id"],
        "block_reason": result["block_reason"],
        "result": result["result"]
    }, result["status_code"]
