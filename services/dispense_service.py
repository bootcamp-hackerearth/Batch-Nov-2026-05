"""
F-03: Dispense against an active order using FEFO (first expiry, first out).

If one batch is not enough, it takes the rest from the next batch.
Everything is saved in one database transaction: if anything fails,
nothing is saved (all or nothing).
"""

from decimal import Decimal

from clock import today
from database import db
from errors import Conflict, Invalid, NotFound
from models import Batch, MedicationOrder
from services.stock_service import StockService


class DispenseService:

    def __init__(self, stock=None):
        self.stock = stock or StockService()

    def fefo_batches(self, product_id):
        batches = Batch.query.filter_by(product_id=product_id).all()

        good = []
        for b in batches:
            if b.status in ("available", "near_expiry") and b.expiry_date > today() and b.quantity_on_hand > 0:
                good.append(b)

        # earliest expiry first
        good.sort(key=lambda b: b.expiry_date)
        return good

    def dispense(self, order_id, quantity, actor_id="pharmacy"):
        quantity = Decimal(str(quantity))
        if quantity <= 0:
            raise Invalid("quantity must be greater than zero")

        order = db.session.get(MedicationOrder, order_id)
        if order is None:
            raise NotFound("order not found")
        if order.status != "active":
            raise Conflict("order not active")

        batches = self.fefo_batches(order.product_id)

        total = sum(b.quantity_on_hand for b in batches)
        if total < quantity:
            raise Conflict("no available batch")

        movements = []
        need = quantity
        for b in batches:
            if need == 0:
                break
            take = min(b.quantity_on_hand, need)
            movements.append(self.stock.move(b, "dispense", -take, actor_id, order_id=order_id))
            need -= take

        db.session.commit()
        return movements