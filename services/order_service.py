"""Medication orders (in a real hospital these come from the EHR via FHIR)."""

from decimal import Decimal

from clock import to_datetime
from database import db
from errors import Conflict, Invalid, NotFound
from models import MedicationOrder, Product


class OrderService:

    def create(self, order_id, patient_id, product_id, dose, unit, route, scheduled_time):
        for field, value in {"order_id": order_id, "patient_id": patient_id,
                             "unit": unit, "route": route}.items():
            if not value or not str(value).strip():
                raise Invalid(f"{field} is required")
        if db.session.get(MedicationOrder, order_id):
            raise Conflict("order_id already exists")
        if db.session.get(Product, product_id) is None:
            raise NotFound("product not found")
        if Decimal(str(dose)) <= 0:
            raise Invalid("dose must be greater than zero")

        order = MedicationOrder(order_id=order_id, patient_id=patient_id,
                                product_id=product_id, dose=dose, unit=unit, route=route,
                                scheduled_time=to_datetime(scheduled_time), status="active")
        db.session.add(order)
        db.session.commit()
        return order

    def get(self, order_id):
        order = db.session.get(MedicationOrder, order_id)
        if order is None:
            raise NotFound("order not found")
        return order

    def list(self, patient_id=None):
        query = MedicationOrder.query
        if patient_id:
            query = query.filter_by(patient_id=patient_id)
        return query.order_by(MedicationOrder.scheduled_time).all()

    def cancel(self, order_id):
        order = self.get(order_id)
        if order.status != "active":
            raise Conflict("only active orders can be cancelled")
        order.status = "cancelled"
        db.session.commit()
        return order
