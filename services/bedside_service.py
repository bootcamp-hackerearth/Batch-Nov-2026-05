"""
F-04: Bedside verification (R-01).

The nurse scans the wristband and the medicine, and enters dose and route.
We compare all of it against ONE order. Any mismatch blocks the dose.
Every attempt, allowed or blocked, is saved. There is no override.
"""

from datetime import timedelta
from decimal import Decimal

from clock import now, to_datetime
from config import ADMIN_WINDOW_MINUTES
from database import db
from models import Administration, Batch, MedicationOrder, Movement
from services.product_service import ProductService


class BedsideService:

    def __init__(self, products=None):
        self.products = products or ProductService()

    def active_orders(self, patient_id):
        """What the nurse sees after scanning the wristband."""
        return (MedicationOrder.query
                .filter_by(patient_id=patient_id, status="active")
                .order_by(MedicationOrder.scheduled_time)
                .all())

    def dispensed_batch_id(self, order_id):
        movement = Movement.query.filter_by(order_id=order_id, type="dispense").first()
        if movement:
            return movement.batch_id
        return None

    def verify(self, order_id, scanned_patient_id, scanned_barcode, dose, route,
               nurse_id=None, at=None, batch_id=None):
        at = to_datetime(at) or now()
        batch_id = batch_id or self.dispensed_batch_id(order_id) #None when order_id not present

        reason = self._check(order_id, scanned_patient_id, scanned_barcode,
                             dose, route, at, batch_id)

        record = Administration(order_id=order_id, batch_id=batch_id, nurse_id=nurse_id,
                                scanned_patient_id=scanned_patient_id,
                                scanned_barcode=scanned_barcode,
                                result="blocked" if reason else "administered",
                                block_reason=reason, at=at)
        db.session.add(record)

        if not reason:
            # dose given - close the order so it cannot be given twice
            db.session.get(MedicationOrder, order_id).status = "completed"

        db.session.commit()
        return record

    

    def _check(self, order_id, patient_id, barcode, dose, route, at, batch_id):
        order = db.session.get(MedicationOrder, order_id)
        if order is None or order.status != "active":
            return "order not active"

        product = self.products.find_by_barcode(barcode)
        if product is None:
            return "unknown product"                                    

        if patient_id != order.patient_id:
            return "patient mismatch"                                  

        if product.product_id != order.product_id:
            return "product mismatch"

        if Decimal(str(dose)) != Decimal(str(order.dose)):              # tolerance 0
            return "dose mismatch"

        if str(route).strip().lower() != order.route.strip().lower():
            return "route mismatch"

        if abs(at - order.scheduled_time) > timedelta(minutes=ADMIN_WINDOW_MINUTES):
            return "outside window"                                    

        if batch_id is not None:                                      
            # "empty" is fine here: dispensing may have used up the batch,
            # but the dose is already in the nurse's hand. Quarantined is not.
            batch = db.session.get(Batch, batch_id)
            if batch is None or batch.product_id != product.product_id:
                return "batch not usable"
            if batch.status not in Batch.USABLE_STATUSES and batch.status != "empty":
                return "batch not usable"
            if batch.expiry_date <= at.date():
                return "batch not usable"

        return None
