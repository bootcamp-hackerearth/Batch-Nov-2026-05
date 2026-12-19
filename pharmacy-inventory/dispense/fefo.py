import uuid
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from extensions import db
from models import Product, Batch, MedicationOrder, Movement
from controlled.ledger import add_ledger_entry


class DispenseManager:

    def dispense_medication(self, order_id, quantity, actor_id):
        try:
            order = db.session.get(MedicationOrder, order_id)

            if order is None:
                return {"error": "Medication order not found"}, 404

            if order.status != "active":
                return {"error": "Medication order is not active"}, 409

            product = db.session.get(Product, order.product_id)

            if product is None:
                return {"error": "Product not found"}, 404

            today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

            batches = db.session.query(Batch).filter(
                Batch.product_id == order.product_id,
                Batch.status.in_(["available", "near_expiry"]),
                Batch.quantity_on_hand > 0,
                Batch.expiry_date > today
            ).order_by(
                Batch.expiry_date.asc(),
                Batch.received_at.asc()
            ).with_for_update().all()

            total_available = sum(
                (Decimal(str(batch.quantity_on_hand)) for batch in batches),
                Decimal("0")
            )

            if total_available < quantity:
                db.session.rollback()
                return {"error": "Not enough available stock"}, 409

            remaining = quantity
            movements_created = []

            for batch in batches:
                if remaining <= 0:
                    break

                batch_quantity = Decimal(str(batch.quantity_on_hand))
                take_quantity = min(batch_quantity, remaining)

                batch.quantity_on_hand = batch_quantity - take_quantity

                if batch.quantity_on_hand == 0:
                    batch.status = "empty"

                movement_id = str(uuid.uuid4())
                signed_quantity = -take_quantity

                movement = Movement(
                    movement_id=movement_id,
                    batch_id=batch.batch_id,
                    type="dispense",
                    quantity=signed_quantity,
                    order_id=order.order_id,
                    actor_id=actor_id
                )

                db.session.add(movement)
                db.session.flush()

                add_ledger_entry(movement)

                movements_created.append({
                    "movement_id": movement_id,
                    "batch_id": batch.batch_id,
                    "quantity": str(signed_quantity)
                })

                remaining -= take_quantity

            db.session.commit()

            return {
                "message": "Medicine dispensed successfully",
                "order_id": order.order_id,
                "quantity_dispensed": str(quantity),
                "movements": movements_created
            }, 200

        except Exception:
            db.session.rollback()
            return {"error": "Dispensing could not be processed"}, 500