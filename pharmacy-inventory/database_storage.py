from contextlib import contextmanager
from datetime import date, datetime
from zoneinfo import ZoneInfo
from database import SessionLocal
from models.product import Product
from models.barcode import ProductBarcode
from models.batch import Batch
from models.order import MedicationOrder
from models.movement import StockMovement
from models.ledger import ControlledLedger
from models.administration import Administration
from models.handover import ControlledHandover
from models.handover_count import HandoverCount
from models.discrepancy import Discrepancy


LOCAL_TIMEZONE = ZoneInfo("Asia/Kolkata")

# SHARED SESSION AND TRANSACTION MANAGEMENT

@contextmanager
def database_transaction():
    session = SessionLocal()

    try:
        yield session
        session.commit()

    except Exception:
        session.rollback()
        raise

    finally:
        session.close()


@contextmanager
def _session_scope(session=None):
    if session is not None:
        yield session
    else:
        with database_transaction() as new_session:
            yield new_session


# DATA CONVERSION HELPERS

def _to_datetime(value):
    if value is None:
        return None

    if isinstance(value, str):
        value = datetime.fromisoformat(value)

    if not isinstance(value, datetime):
        raise TypeError("Expected a datetime or ISO-formatted datetime string.")

    if value.tzinfo is None:
        value = value.replace(tzinfo=LOCAL_TIMEZONE)

    return value.replace(tzinfo=None)


def _to_local_datetime(value):
    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=LOCAL_TIMEZONE)

    return value.astimezone(LOCAL_TIMEZONE)


def _to_date(value):
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, str):
        return date.fromisoformat(value)

    if isinstance(value, date):
        return value

    raise TypeError("Expected a date, datetime, or ISO-formatted date string.")


def _to_float(value):
    if value is None:
        return None

    return float(value)


# LOAD FUNCTIONS

def load_product_data():
    session = SessionLocal()

    try:
        products = session.query(Product).order_by(
            Product.product_id
        ).all()

        barcode_records = session.query(ProductBarcode).order_by(
            ProductBarcode.barcode
        ).all()

        barcode_mappings = []

        for item in barcode_records:
            barcode_mappings.append({
                "barcode": item.barcode,
                "product_id": item.product_id,
                "symbology": item.symbology
            })

        product_data = []

        for item in products:
            barcodes = [
                mapping["barcode"]
                for mapping in barcode_mappings
                if mapping["product_id"] == item.product_id
            ]

            product_data.append({
                "product_id": item.product_id,
                "name": item.name,
                "form": item.form,
                "strength": item.strength,
                "standard_unit": item.standard_unit,
                "controlled_schedule": item.controlled_schedule,
                "barcodes": barcodes
            })

        return {
            "products": product_data,
            "barcode_mappings": barcode_mappings
        }

    finally:
        session.close()


def load_batch_data():
    session = SessionLocal()

    try:
        records = session.query(Batch).order_by(
            Batch.batch_id
        ).all()

        batches = []

        for item in records:
            batches.append({
                "batch_id": item.batch_id,
                "product_id": item.product_id,
                "lot_number": item.lot_number,
                "expiry_date": item.expiry_date,
                "quantity_on_hand": item.quantity_on_hand,
                "location": item.location,
                "status": item.status,
                "received_at": _to_local_datetime(item.received_at),
                "note": item.note or ""
            })

        return batches

    finally:
        session.close()


def load_order_data():
    session = SessionLocal()

    try:
        records = session.query(MedicationOrder).order_by(
            MedicationOrder.order_id
        ).all()

        orders = []

        for item in records:
            orders.append({
                "order_id": item.order_id,
                "patient_id": item.patient_id,
                "product_id": item.product_id,
                "dose": _to_float(item.dose),
                "unit": item.unit,
                "route": item.route,
                "scheduled_time": _to_local_datetime(
                    item.scheduled_time
                ).isoformat(),
                "status": item.status
            })

        return orders

    finally:
        session.close()


def load_movement_data():
    session = SessionLocal()

    try:
        records = session.query(StockMovement).order_by(
            StockMovement.movement_time,
            StockMovement.movement_id
        ).all()

        movements = []

        for item in records:
            movements.append({
                "movement_id": item.movement_id,
                "batch_id": item.batch_id,
                "product_id": item.product_id,
                "type": item.movement_type,
                "quantity": _to_float(item.quantity),
                "reason": item.reason,
                "order_id": item.order_id,
                "actor_id": item.actor_id,
                "at": _to_local_datetime(
                    item.movement_time
                ).isoformat()
            })

        return movements

    finally:
        session.close()


def load_ledger_data():
    session = SessionLocal()

    try:
        records = session.query(ControlledLedger).order_by(
            ControlledLedger.entry_time,
            ControlledLedger.entry_id
        ).all()

        ledger = []

        for item in records:
            ledger.append({
                "entry_id": item.entry_id,
                "product_id": item.product_id,
                "location": item.location,
                "movement_id": item.movement_id,
                "quantity": _to_float(item.quantity),
                "running_balance": _to_float(item.running_balance),
                "at": _to_local_datetime(
                    item.entry_time
                ).isoformat()
            })

        return ledger

    finally:
        session.close()


def load_administration_data():
    session = SessionLocal()

    try:
        records = session.query(Administration).order_by(
            Administration.administered_at,
            Administration.admin_id
        ).all()

        administrations = []

        for item in records:
            administrations.append({
                "admin_id": item.admin_id,
                "order_id": item.order_id,
                "batch_id": item.batch_id,
                "scanned_patient_id": item.scanned_patient_id,
                "scanned_barcode": item.scanned_barcode,
                "result": item.result,
                "block_reason": item.block_reason,
                "at": _to_local_datetime(
                    item.administered_at
                ).isoformat()
            })

        return administrations

    finally:
        session.close()


def load_handover_data():
    session = SessionLocal()

    try:
        handover_records = session.query(ControlledHandover).order_by(
            ControlledHandover.handover_time
        ).all()

        count_records = session.query(HandoverCount).order_by(
            HandoverCount.product_id
        ).all()

        counts_by_handover = {}

        for count in count_records:
            counts_by_handover.setdefault(
                count.handover_id, []
            ).append({
                "product_id": count.product_id,
                "counted": _to_float(count.counted)
            })

        handovers = []

        for item in handover_records:
            handovers.append({
                "handover_id": item.handover_id,
                "location": item.location,
                "counts": counts_by_handover.get(
                    item.handover_id, []
                ),
                "staff_1": item.staff_1,
                "staff_2": item.staff_2,
                "at": _to_local_datetime(
                    item.handover_time
                ).isoformat(),
                "discrepancy_count": item.discrepancy_count
            })

        return handovers

    finally:
        session.close()


def load_discrepancy_data():
    session = SessionLocal()

    try:
        records = session.query(Discrepancy).order_by(
            Discrepancy.opened_at,
            Discrepancy.case_id
        ).all()

        discrepancies = []

        for item in records:
            discrepancies.append({
                "case_id": item.case_id,
                "product_id": item.product_id,
                "location": item.location,
                "expected": _to_float(item.ledger),
                "counted": _to_float(item.counted),
                "variance": _to_float(item.variance),
                "status": item.status,
                "opened_at": _to_local_datetime(
                    item.opened_at
                ).isoformat(),
                "staff_1": item.staff_1,
                "staff_2": item.staff_2
            })

        return discrepancies

    finally:
        session.close()


def load_all_data():
    product_data = load_product_data()

    return {
        "products": product_data["products"],
        "barcode_mappings": product_data["barcode_mappings"],
        "batches": load_batch_data(),
        "orders": load_order_data(),
        "movements": load_movement_data(),
        "administrations": load_administration_data(),
        "ledger": load_ledger_data(),
        "handovers": load_handover_data(),
        "discrepancies": load_discrepancy_data()
    }


# SAVE FUNCTIONS

def save_product_data(product, barcode_mappings, session=None):
    with _session_scope(session) as db:
        product_id = product["product_id"]

        existing_product = db.query(Product).filter_by(
            product_id=product_id
        ).first()

        if existing_product:
            existing_product.name = product["name"]
            existing_product.form = product["form"]
            existing_product.strength = product["strength"]
            existing_product.standard_unit = product["standard_unit"]
            existing_product.controlled_schedule = product[
                "controlled_schedule"
            ]

        else:
            db.add(Product(
                product_id=product_id,
                name=product["name"],
                form=product["form"],
                strength=product["strength"],
                standard_unit=product["standard_unit"],
                controlled_schedule=product["controlled_schedule"]
            ))

        db.flush()

        current_mappings = [
            item for item in barcode_mappings
            if item["product_id"] == product_id
        ]

        current_barcodes = {
            item["barcode"] for item in current_mappings
        }

        if len(current_barcodes) != len(current_mappings):
            raise ValueError("Duplicate barcode supplied for this product.")

        existing_barcodes = db.query(ProductBarcode).filter_by(
            product_id=product_id
        ).all()

        for existing in existing_barcodes:
            if existing.barcode not in current_barcodes:
                db.delete(existing)

        for barcode in current_mappings:
            existing_barcode = db.query(ProductBarcode).filter_by(
                barcode=barcode["barcode"]
            ).first()

            if existing_barcode:
                if existing_barcode.product_id != product_id:
                    raise ValueError(
                        f"Barcode {barcode['barcode']} already belongs "
                        "to another product."
                    )

                existing_barcode.symbology = barcode.get(
                    "symbology", "UNKNOWN"
                )

            else:
                db.add(ProductBarcode(
                    barcode=barcode["barcode"],
                    product_id=product_id,
                    symbology=barcode.get("symbology", "UNKNOWN")
                ))

        db.flush()


def delete_product_data(product_id, session=None):
    with _session_scope(session) as db:

        product = db.query(Product).filter_by(
            product_id=product_id
        ).first()

        if product is None:
            return False

        db.query(ProductBarcode).filter_by(
            product_id=product_id
        ).delete(synchronize_session=False)

        db.delete(product)
        db.flush()

        return True

def save_batch_data(batch, session=None):
    with _session_scope(session) as db:
        existing = db.query(Batch).filter_by(
            batch_id=batch["batch_id"]
        ).first()

        received_at = _to_datetime(batch.get("received_at"))

        values = {
            "product_id": batch["product_id"],
            "lot_number": batch["lot_number"],
            "expiry_date": _to_date(batch["expiry_date"]),
            "quantity_on_hand": batch["quantity_on_hand"],
            "location": batch["location"],
            "status": batch["status"],
            "note": batch.get("note", "")
        }

        if existing:
            for key, value in values.items():
                setattr(existing, key, value)

            if received_at is not None:
                existing.received_at = received_at

        else:
            values["batch_id"] = batch["batch_id"]

            if received_at is not None:
                values["received_at"] = received_at

            db.add(Batch(**values))

        db.flush()


def save_movement_data(movement, session=None):
    with _session_scope(session) as db:
        existing = db.query(StockMovement).filter_by(
            movement_id=movement["movement_id"]
        ).first()

        movement_time = _to_datetime(movement["at"])

        values = {
            "batch_id": movement["batch_id"],
            "product_id": movement["product_id"],
            "movement_type": movement["type"],
            "quantity": movement["quantity"],
            "reason": movement["reason"],
            "order_id": movement.get("order_id"),
            "actor_id": movement.get("actor_id"),
            "movement_time": movement_time
        }

        if existing:
            for key, value in values.items():
                setattr(existing, key, value)

        else:
            values["movement_id"] = movement["movement_id"]
            db.add(StockMovement(**values))

        db.flush()


def save_order_data(order, session=None):
    with _session_scope(session) as db:
        existing = db.query(MedicationOrder).filter_by(
            order_id=order["order_id"]
        ).first()

        values = {
            "patient_id": order["patient_id"],
            "product_id": order["product_id"],
            "dose": order["dose"],
            "unit": order["unit"],
            "route": order["route"],
            "scheduled_time": _to_datetime(order["scheduled_time"]),
            "status": order["status"]
        }

        if existing:
            for key, value in values.items():
                setattr(existing, key, value)

        else:
            values["order_id"] = order["order_id"]
            db.add(MedicationOrder(**values))

        db.flush()


def save_administration_data(administration, session=None):
    with _session_scope(session) as db:
        existing = db.query(Administration).filter_by(
            admin_id=administration["admin_id"]
        ).first()

        values = {
            "order_id": administration["order_id"],
            "batch_id": administration.get("batch_id"),
            "scanned_patient_id": administration["scanned_patient_id"],
            "scanned_barcode": administration["scanned_barcode"],
            "result": administration["result"],
            "block_reason": administration.get("block_reason"),
            "administered_at": _to_datetime(administration["at"])
        }

        if existing:
            for key, value in values.items():
                setattr(existing, key, value)

        else:
            values["admin_id"] = administration["admin_id"]
            db.add(Administration(**values))

        db.flush()


def save_ledger_data(entry, session=None):
    with _session_scope(session) as db:
        existing = db.query(ControlledLedger).filter_by(
            entry_id=entry["entry_id"]
        ).first()

        values = {
            "product_id": entry["product_id"],
            "location": entry["location"],
            "movement_id": entry["movement_id"],
            "quantity": entry["quantity"],
            "running_balance": entry["running_balance"],
            "entry_time": _to_datetime(entry["at"])
        }

        if existing:
            for key, value in values.items():
                setattr(existing, key, value)

        else:
            values["entry_id"] = entry["entry_id"]
            db.add(ControlledLedger(**values))

        db.flush()


def save_handover_data(handover, session=None):
    with _session_scope(session) as db:
        existing = db.query(ControlledHandover).filter_by(
            handover_id=handover["handover_id"]
        ).first()

        values = {
            "location": handover["location"],
            "staff_1": handover["staff_1"],
            "staff_2": handover["staff_2"],
            "handover_time": _to_datetime(handover["at"]),
            "discrepancy_count": handover["discrepancy_count"]
        }

        if existing:
            for key, value in values.items():
                setattr(existing, key, value)

        else:
            values["handover_id"] = handover["handover_id"]
            db.add(ControlledHandover(**values))

        db.flush()

        existing_counts = db.query(HandoverCount).filter_by(
            handover_id=handover["handover_id"]
        ).all()

        current_counts = {}

        for count in handover["counts"]:
            product_id = count["product_id"]

            if product_id in current_counts:
                raise ValueError(
                    f"Duplicate handover count for product {product_id}."
                )

            current_counts[product_id] = count["counted"]

        for existing_count in existing_counts:
            if existing_count.product_id not in current_counts:
                db.delete(existing_count)

        for product_id, counted in current_counts.items():
            existing_count = db.query(HandoverCount).filter_by(
                handover_id=handover["handover_id"],
                product_id=product_id
            ).first()

            if existing_count:
                existing_count.counted = counted

            else:
                db.add(HandoverCount(
                    handover_id=handover["handover_id"],
                    product_id=product_id,
                    counted=counted
                ))

        db.flush()


def save_discrepancy_data(discrepancy, session=None):
    with _session_scope(session) as db:
        existing = db.query(Discrepancy).filter_by(
            case_id=discrepancy["case_id"]
        ).first()

        values = {
            "product_id": discrepancy["product_id"],
            "location": discrepancy["location"],
            "ledger": discrepancy["expected"],
            "counted": discrepancy["counted"],
            "variance": discrepancy["variance"],
            "status": discrepancy["status"],
            "opened_at": _to_datetime(discrepancy["opened_at"]),
            "staff_1": discrepancy.get("staff_1"),
            "staff_2": discrepancy.get("staff_2")
        }

        if existing:
            for key, value in values.items():
                setattr(existing, key, value)

        else:
            values["case_id"] = discrepancy["case_id"]
            db.add(Discrepancy(**values))

        db.flush()
