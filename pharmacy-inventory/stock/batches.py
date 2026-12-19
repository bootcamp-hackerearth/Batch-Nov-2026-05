
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo
from functools import wraps
import logging
import time
import uuid

from extensions import db
from models import Product, Batch, Movement
from controlled.ledger import add_ledger_entry


logger = logging.getLogger(__name__)


def timed(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            yield from func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            logger.info(
                "%s completed in %.6f seconds",
                func.__name__,
                elapsed
            )

    return wrapper


class StockManager:

    @staticmethod
    def batch_data(batch):
        return {
            "batch_id": batch.batch_id,
            "product_id": batch.product_id,
            "lot_number": batch.lot_number,
            "expiry_date": batch.expiry_date.isoformat(),
            "quantity_on_hand": str(batch.quantity_on_hand),
            "location": batch.location,
            "status": batch.status,
            "received_at": batch.received_at.isoformat()
            if batch.received_at else None,
        }

    @staticmethod
    def _record_movement(batch, movement_type, quantity, actor_id, reason=None):
        movement = Movement(
            movement_id=str(uuid.uuid4()),
            batch_id=batch.batch_id,
            type=movement_type,
            quantity=quantity,
            actor_id=actor_id,
            reason=reason
        )

        db.session.add(movement)
        db.session.flush()

        add_ledger_entry(movement)

        return movement

    @classmethod
    def receive_stock(
        cls, product_id, lot_number, expiry_date, quantity, location
    ):
        try:
            expiry = date.fromisoformat(expiry_date)
            quantity = Decimal(str(quantity))
        except (ValueError, TypeError, InvalidOperation):
            return {
                "status_code": 422,
                "error": "Invalid expiry date or quantity"
            }

        if not quantity.is_finite() or quantity <= 0:
            return {
                "status_code": 422,
                "error": "Quantity must be positive"
            }

        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

        if expiry < today:
            return {
                "status_code": 422,
                "error": "Expiry date cannot be in the past"
            }

        product = db.session.get(Product, product_id)

        if product is None:
            return {
                "status_code": 404,
                "error": "Product does not exist"
            }

        try:
            days_remaining = (expiry - today).days
            status = "near_expiry" if days_remaining <= 30 else "available"

            received_at = datetime.now(
                ZoneInfo("Asia/Kolkata")
            ).replace(tzinfo=None)

            batch = Batch(
                batch_id=str(uuid.uuid4()),
                product_id=product_id,
                lot_number=lot_number.strip(),
                expiry_date=expiry,
                quantity_on_hand=quantity,
                location=location.strip(),
                status=status,
                received_at=received_at
            )

            db.session.add(batch)
            db.session.flush()

            movement = cls._record_movement(
                batch,
                "receive",
                quantity,
                "system",
                "Stock received"
            )

            db.session.commit()

            return {
                "status_code": 201,
                "batch": batch,
                "movement": movement
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 500,
                "error": "Receipt could not be processed"
            }

    @classmethod
    def view_batches(cls):
        batches = Batch.query.order_by(
            Batch.expiry_date.asc(),
            Batch.received_at.asc()
        ).all()

        return [cls.batch_data(batch) for batch in batches]

    @classmethod
    @timed
    def stream_batches(cls):
        batches = Batch.query.order_by(
            Batch.expiry_date.asc(),
            Batch.received_at.asc()
        ).yield_per(100)

        for batch in batches:
            yield cls.batch_data(batch)

    @classmethod
    def view_movements(cls):
        movements = Movement.query.order_by(Movement.at.asc()).all()

        return [
            {
                "movement_id": movement.movement_id,
                "batch_id": movement.batch_id,
                "type": movement.type,
                "quantity": str(movement.quantity),
                "actor_id": movement.actor_id,
                "reason": movement.reason,
                "at": movement.at.isoformat() if movement.at else None
            }
            for movement in movements
        ]

    @classmethod
    def quarantine_batch(cls, batch_id):
        batch = db.session.get(Batch, batch_id)

        if batch is None:
            return {
                "status_code": 404,
                "error": "Batch not found"
            }

        try:
            batch.status = "quarantined"
            db.session.commit()

            return {
                "status_code": 200,
                "batch": batch
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 500,
                "error": "Unable to quarantine batch"
            }

    @classmethod
    def adjust_batch(cls, batch_id, quantity, actor_id, reason):
        try:
            quantity = Decimal(str(quantity))
        except (InvalidOperation, TypeError, ValueError):
            return {
                "status_code": 422,
                "error": "Invalid adjustment quantity"
            }

        if not quantity.is_finite() or quantity == 0:
            return {
                "status_code": 422,
                "error": "Adjustment quantity must be non-zero"
            }

        batch = db.session.get(Batch, batch_id)

        if batch is None:
            return {
                "status_code": 404,
                "error": "Batch not found"
            }

        new_quantity = Decimal(str(batch.quantity_on_hand)) + quantity

        if new_quantity < 0:
            return {
                "status_code": 422,
                "error": "Adjustment would make stock negative"
            }

        try:
            batch.quantity_on_hand = new_quantity

            if new_quantity == 0:
                batch.status = "empty"
            elif batch.status == "empty":
                batch.status = "available"

            movement = cls._record_movement(
                batch,
                "adjust",
                quantity,
                actor_id.strip(),
                reason.strip()
            )

            db.session.commit()

            return {
                "status_code": 200,
                "batch": batch,
                "movement": movement
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 500,
                "error": "Unable to adjust stock"
            }

    @classmethod
    def issue_stock(cls, batch_id, quantity, actor_id="system"):
        try:
            quantity = Decimal(str(quantity))
        except (InvalidOperation, TypeError, ValueError):
            return {
                "status_code": 422,
                "error": "Invalid quantity"
            }

        if not quantity.is_finite() or quantity <= 0:
            return {
                "status_code": 422,
                "error": "Quantity must be greater than zero"
            }

        batch = db.session.get(Batch, batch_id)

        if batch is None:
            return {
                "status_code": 404,
                "error": "Batch not found"
            }

        if batch.status != "available":
            return {
                "status_code": 409,
                "error": "Batch is not available"
            }

        current_quantity = Decimal(str(batch.quantity_on_hand))

        if current_quantity < quantity:
            return {
                "status_code": 409,
                "error": "Insufficient stock"
            }

        try:
            batch.quantity_on_hand = current_quantity - quantity

            if batch.quantity_on_hand == 0:
                batch.status = "empty"

            movement = cls._record_movement(
                batch,
                "issue",
                -quantity,
                actor_id,
                "Stock issued"
            )

            db.session.commit()

            return {
                "status_code": 200,
                "batch": batch,
                "movement": movement
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 500,
                "error": "Stock issue could not be processed"
            }
