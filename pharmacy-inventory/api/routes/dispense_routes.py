
import uuid
from decimal import Decimal, InvalidOperation
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Blueprint, jsonify, request

from database_storage import (
    database_transaction,
    save_batch_data,
    save_movement_data,
    save_ledger_data,
)

from models.product import Product
from models.batch import Batch
from models.order import MedicationOrder
from models.movement import StockMovement
from models.ledger import ControlledLedger

from dispense.fefo import DispensingManager


dispense_bp = Blueprint(
    "dispensing",
    __name__,
    url_prefix="/api/dispense"
)

INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")


def serialize_movement(movement):
    return {
        "movement_id": movement["movement_id"],
        "batch_id": movement["batch_id"],
        "product_id": movement["product_id"],
        "type": movement["type"],
        "quantity": float(movement["quantity"]),
        "reason": movement["reason"],
        "order_id": movement.get("order_id"),
        "actor_id": movement.get("actor_id"),
        "at": movement["at"],
    }


@dispense_bp.route("", methods=["POST"])
def dispense_medication_api():

    request_data = request.get_json(silent=True)

    if not request_data:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "Request body must contain valid JSON"
        }), 400

    order_id = request_data.get("order_id")
    actor_id = request_data.get("actor_id")
    quantity = request_data.get("quantity")

    if not order_id or not actor_id or quantity is None:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "order_id, actor_id and quantity are required"
        }), 400

    try:
        requested_quantity = Decimal(str(quantity))

        if not requested_quantity.is_finite() or requested_quantity <= 0:
            raise ValueError

        if requested_quantity != requested_quantity.to_integral_value():
            return jsonify({
                "status_code": 400,
                "result": "error",
                "error": "Quantity must be a whole number"
            }), 400

    except (InvalidOperation, ValueError, TypeError):
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": "Quantity must be a valid positive number"
        }), 400

    try:
        with database_transaction() as session:

            order_record = (
                session.query(MedicationOrder)
                .filter(
                    MedicationOrder.order_id == order_id
                )
                .with_for_update()
                .first()
            )

            if order_record is None:
                return jsonify({
                    "status_code": 404,
                    "result": "error",
                    "error": "Medication order not found"
                }), 404

            if order_record.status.lower() != "active":
                return jsonify({
                    "status_code": 400,
                    "result": "error",
                    "error": "Medication order is not active"
                }), 400

            batch_records = (
                session.query(Batch)
                .with_for_update()
                .all()
            )

            product_records = session.query(Product).all()

            ledger_records = (
                session.query(ControlledLedger)
                .order_by(
                    ControlledLedger.entry_time,
                    ControlledLedger.entry_id
                )
                .all()
            )

            data = {
                "medication_order": [{
                    "order_id": order_record.order_id,
                    "patient_id": order_record.patient_id,
                    "product_id": order_record.product_id,
                    "dose": order_record.dose,
                    "unit": order_record.unit,
                    "route": order_record.route,
                    "scheduled_time": order_record.scheduled_time.isoformat(),
                    "status": order_record.status,
                }],

                "batch": [
                    {
                        "batch_id": item.batch_id,
                        "product_id": item.product_id,
                        "lot_number": item.lot_number,
                        "expiry_date": item.expiry_date,
                        "quantity_on_hand": item.quantity_on_hand,
                        "location": item.location,
                        "status": item.status,
                        "received_at": (
                            item.received_at.replace(
                                tzinfo=INDIA_TIMEZONE
                            )
                            if item.received_at
                            and item.received_at.tzinfo is None
                            else item.received_at
                        ),
                        "note": item.note,
                    }
                    for item in batch_records
                ],

                "product": [
                    {
                        "product_id": item.product_id,
                        "controlled_schedule": item.controlled_schedule,
                    }
                    for item in product_records
                ],

                "controlled_ledger": [
                    {
                        "entry_id": item.entry_id,
                        "product_id": item.product_id,
                        "location": item.location,
                        "movement_id": item.movement_id,
                        "quantity": item.quantity,
                        "running_balance": item.running_balance,
                        "at": (
                            item.entry_time.isoformat()
                            if item.entry_time
                            else None
                        ),
                    }
                    for item in ledger_records
                ],

                "movement": [],
            }

            original_quantities = {
                item.batch_id: item.quantity_on_hand
                for item in batch_records
            }

            dispensing_manager = DispensingManager(data)

            result = dispensing_manager.dispense_medication(
                order_id,
                requested_quantity,
                actor_id,
            )

            if not result:
                return jsonify({
                    "status_code": 400,
                    "result": "error",
                    "error": "No stock movements were generated"
                }), 400

            batch_lookup = {
                item.batch_id: item
                for item in batch_records
            }

            for batch_data in data["batch"]:

                original_quantity = original_quantities.get(
                    batch_data["batch_id"]
                )

                if (
                    original_quantity is not None
                    and batch_data["quantity_on_hand"] != original_quantity
                ):
                    save_batch_data(batch_data, session=session)

            movement_id_mapping = {}

            for movement in result:

                old_movement_id = movement["movement_id"]
                new_movement_id = uuid.uuid4().hex[:20]

                movement_id_mapping[old_movement_id] = new_movement_id

                movement["movement_id"] = new_movement_id

                batch_record = batch_lookup.get(
                    movement["batch_id"]
                )

                if batch_record is None:
                    raise ValueError(
                        "Batch not found for generated stock movement"
                    )

                movement["product_id"] = batch_record.product_id
                movement["reason"] = "Medication dispensed"

                save_movement_data(
                    movement,
                    session=session
                )

            new_ledger_entries = data["controlled_ledger"][
                len(ledger_records):
            ]

            for entry in new_ledger_entries:

                old_movement_id = entry["movement_id"]

                entry["movement_id"] = movement_id_mapping.get(
                    old_movement_id,
                    old_movement_id
                )

                save_ledger_data(
                    entry,
                    session=session
                )

            serialized_movements = [
                serialize_movement(movement)
                for movement in result
            ]

            return jsonify({
                "status_code": 200,
                "result": "success",
                "message": "Medication dispensed successfully",
                "order_id": order_id,
                "quantity_dispensed": float(requested_quantity),
                "movements": serialized_movements,
            }), 200

    except ValueError as error:
        return jsonify({
            "status_code": 400,
            "result": "error",
            "error": str(error)
        }), 400

    except Exception as error:
        return jsonify({
            "status_code": 500,
            "result": "error",
            "error": str(error)
        }), 500
