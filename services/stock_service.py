"""
F-02: Batch and stock.

Stock is kept per batch. Every change to stock goes through move(), which
writes an append-only movement, updates the batch quantity and, for
controlled drugs, writes the ledger row (F-06).
"""

from decimal import Decimal

from clock import now, to_date, today
from database import db
from errors import Conflict, Invalid, NotFound
from models import Batch, Movement, Product
from services.ledger_service import LedgerService


class StockService:

    def __init__(self, ledger=None):
        self.ledger = ledger or LedgerService()

    # ---------- reading ----------

    def get_batch(self, batch_id):
        batch = db.session.get(Batch, batch_id)
        if batch is None:
            raise NotFound("batch not found")
        return batch

    def list_batches(self, product_id=None):
        query = Batch.query
        if product_id:
            query = query.filter_by(product_id=product_id)
        return query.order_by(Batch.expiry_date).all()

    def list_movements(self, batch_id=None):
        query = Movement.query
        if batch_id:
            query = query.filter_by(batch_id=batch_id)
        return query.order_by(Movement.at).all()

    # ---------- the one place where stock changes ----------

    def move(self, batch, movement_type, quantity, actor_id, reason=None, order_id=None, at=None):
        """
        quantity is signed: +20 for stock coming in, -5 for stock going out.
        Does not commit - the public method that called it commits once at the end.
        """
        quantity = Decimal(str(quantity))
        new_qty = Decimal(str(batch.quantity_on_hand)) + quantity
        if new_qty < 0:
            raise Conflict("not enough stock in batch")

        movement = Movement(batch_id=batch.batch_id, type=movement_type, quantity=quantity,
                            order_id=order_id, actor_id=actor_id, reason=reason, at=at or now())
        db.session.add(movement)

        batch.quantity_on_hand = new_qty
        if new_qty == 0:
            batch.status = "empty"
        elif batch.status == "empty":
            batch.status = "available"   # a return refilled an empty batch

        db.session.flush()
        self.ledger.record(movement)       # F-06 hook (does nothing for normal drugs)
        return movement

    # ---------- receiving (creates a batch) ----------

    def receive(self, product_id, lot_number, expiry_date, quantity, location, actor_id="system"):
        if db.session.get(Product, product_id) is None:
            raise NotFound("product not found")

        expiry = to_date(expiry_date)
        if expiry <= today():
            raise Invalid("expiry in the past")
        if Decimal(str(quantity)) <= 0:
            raise Invalid("quantity must be greater than zero")

        batch = Batch(product_id=product_id, lot_number=lot_number, expiry_date=expiry,
                      quantity_on_hand=0, location=location, status="available")
        db.session.add(batch)
        db.session.flush()

        self.move(batch, "receive", quantity, actor_id, reason="stock received")
        db.session.commit()
        return batch

    # ---------- other movements ----------

    def issue(self, batch_id, quantity, actor_id, reason="issued to ward"):
        batch = self._usable_batch(batch_id)
        self._positive(quantity)
        movement = self.move(batch, "issue", -Decimal(str(quantity)), actor_id, reason)
        db.session.commit()
        return movement

    def return_stock(self, batch_id, quantity, actor_id, reason="returned unused"):
        batch = self.get_batch(batch_id)
        self._positive(quantity)
        movement = self.move(batch, "return", quantity, actor_id, reason)
        db.session.commit()
        return movement

    def waste(self, batch_id, quantity, actor_id, reason=None):
        batch = self.get_batch(batch_id)
        self._positive(quantity)
        self._reason(reason)
        movement = self.move(batch, "waste", -Decimal(str(quantity)), actor_id, reason)
        db.session.commit()
        return movement

    def adjust(self, batch_id, quantity, actor_id, reason=None):
        """R-06: corrections are a new adjust movement with a reason (never an edit)."""
        batch = self.get_batch(batch_id)
        self._reason(reason)
        if Decimal(str(quantity)) == 0:
            raise Invalid("adjustment cannot be zero")
        movement = self.move(batch, "adjust", quantity, actor_id, reason)
        db.session.commit()
        return movement

    def quarantine(self, batch_id, reason):
        batch = self.get_batch(batch_id)
        if batch.status == "empty":
            raise Conflict("batch is empty")
        batch.status = "quarantined"
        db.session.commit()
        return batch

    # ---------- FR-04 reorder alerts ----------

    def reorder_alerts(self):
        """Products whose usable stock is at or below their reorder level."""
        alerts = []
        for product in Product.query.all():
            level = Decimal(str(product.reorder_level or 0))
            if level <= 0:
                continue
            on_hand = sum((Decimal(str(b.quantity_on_hand))
                           for b in Batch.query.filter_by(product_id=product.product_id).all()
                           if b.is_usable(today())), Decimal("0"))
            if on_hand <= level:
                alerts.append({"product_id": product.product_id, "name": product.name,
                               "on_hand": float(on_hand), "reorder_level": float(level)})
        return alerts

    # ----- private helpers -----

    def _usable_batch(self, batch_id):
        batch = self.get_batch(batch_id)
        if not batch.is_usable(today()):
            raise Conflict("batch is not usable (quarantined, expired or empty)")
        return batch

    def _positive(self, quantity):
        if Decimal(str(quantity)) <= 0:
            raise Invalid("quantity must be greater than zero")

    def _reason(self, reason):
        if not reason or not str(reason).strip():
            raise Invalid("a reason is required")
