import uuid
from decimal import Decimal

from extensions import db
from models import Product, Batch, Movement, ControlledLedger


def is_controlled(product):
    schedule = (product.controlled_schedule or "").strip().lower()
    return schedule not in ("", "none")


def get_ledger_balance(product_id, location):
    balance = db.session.query(
        db.func.coalesce(db.func.sum(Movement.quantity), 0)
    ).join(
        Batch, Movement.batch_id == Batch.batch_id
    ).filter(
        Batch.product_id == product_id,
        Batch.location == location
    ).scalar()

    return Decimal(str(balance))


def add_ledger_entry(movement):
    batch = db.session.get(Batch, movement.batch_id)

    if batch is None:
        return None

    product = db.session.get(Product, batch.product_id)

    if product is None or not is_controlled(product):
        return None

    existing = ControlledLedger.query.filter_by(
        movement_id=movement.movement_id
    ).first()

    if existing:
        return existing

    balance = get_ledger_balance(product.product_id, batch.location)

    entry = ControlledLedger(
        entry_id=str(uuid.uuid4()),
        product_id=product.product_id,
        location=batch.location,
        movement_id=movement.movement_id,
        running_balance=balance
    )

    db.session.add(entry)
    return entry

