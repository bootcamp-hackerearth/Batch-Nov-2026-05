"""
Database tables, written as classes.

Each class is one table and each object is one row. The columns follow the
data model in the TDD (pages 113-116). Every model inherits to_dict() from
BaseModel, so any row can be turned into JSON the same way.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.dialects.mysql import DATETIME

from database import db
from clock import now

# MySQL needs a length for every text column
ID = db.String(64)
TEXT = db.String(255)

# MySQL DATETIME keeps only whole seconds by default; fsp=6 keeps microseconds
# so rows saved in the same second still sort in the right order
Timestamp = DATETIME(fsp=6)


def new_id():
    return str(uuid.uuid4())


class BaseModel(db.Model):
    """Parent class for all tables. It is not a table itself."""
    __abstract__ = True

    def to_dict(self):
        result = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            if isinstance(value, (date, datetime)):
                value = value.isoformat()
            elif isinstance(value, Decimal):
                value = float(value)
            result[column.name] = value
        return result




class Product(BaseModel):
    __tablename__ = "product"

    VALID_FORMS = ("tablet", "injection", "syrup", "other")

    product_id = db.Column(ID, primary_key=True)
    name = db.Column(TEXT, nullable=False)
    form = db.Column(TEXT, nullable=False)
    strength = db.Column(TEXT, nullable=False)
    controlled_schedule = db.Column(TEXT, nullable=True)   # None, H, H1, X ...
    standard_unit = db.Column(TEXT, nullable=False)
    reorder_level = db.Column(db.Numeric(12, 2), default=0)     # FR-04 reorder alert

    barcodes = db.relationship("ProductBarcode", backref="product", lazy=True)

    def is_controlled(self):
        """True for H, H1, X ... and False for None, '' or 'none'."""
        if self.controlled_schedule is None:
            return False
        return self.controlled_schedule.strip().lower() not in ("", "none")

    def to_dict(self):
        result = super().to_dict()
        result["barcodes"] = [b.barcode for b in self.barcodes]
        result["is_controlled"] = self.is_controlled()
        return result


class ProductBarcode(BaseModel):
    __tablename__ = "product_barcode"

    VALID_SYMBOLOGIES = ("GTIN-14", "GS1-128", "local")

    barcode = db.Column(ID, primary_key=True)
    product_id = db.Column(ID, db.ForeignKey("product.product_id"), nullable=False)
    symbology = db.Column(TEXT, default="local")




class Batch(BaseModel):
    __tablename__ = "batch"

    USABLE_STATUSES = ("available", "near_expiry")   # R-03, R-07

    batch_id = db.Column(ID, primary_key=True, default=new_id)
    product_id = db.Column(ID, db.ForeignKey("product.product_id"), nullable=False)
    lot_number = db.Column(TEXT, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    quantity_on_hand = db.Column(db.Numeric(12, 2), nullable=False)
    location = db.Column(TEXT, nullable=False)
    status = db.Column(TEXT, default="available")  # available, near_expiry, quarantined, empty
    received_at = db.Column(Timestamp, default=now)

    product = db.relationship("Product")

    def is_usable(self, on_date):
        """Can this batch be dispensed or administered on this date?"""
        if self.status not in self.USABLE_STATUSES:
            return False
        if self.expiry_date <= on_date:
            return False
        return True


class Movement(BaseModel):
    """Append-only diary of every stock change (protected by a DB trigger)."""
    __tablename__ = "movement"

    TYPES = ("receive", "issue", "dispense", "administer", "return", "waste", "adjust")

    movement_id = db.Column(ID, primary_key=True, default=new_id)
    batch_id = db.Column(ID, db.ForeignKey("batch.batch_id"), nullable=False)
    type = db.Column(TEXT, nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)    # + in, - out
    order_id = db.Column(ID, nullable=True)
    actor_id = db.Column(ID, nullable=False)
    reason = db.Column(TEXT, nullable=True)
    at = db.Column(Timestamp, default=now)


class MedicationOrder(BaseModel):
    __tablename__ = "medication_order"

    order_id = db.Column(ID, primary_key=True)
    patient_id = db.Column(ID, nullable=False)
    product_id = db.Column(ID, db.ForeignKey("product.product_id"), nullable=False)
    dose = db.Column(db.Numeric(10, 2), nullable=False)
    unit = db.Column(TEXT, nullable=False)
    route = db.Column(TEXT, nullable=False)
    scheduled_time = db.Column(Timestamp, nullable=False)
    status = db.Column(TEXT, default="active")   # active, completed, cancelled




class Administration(BaseModel):
    """Every bedside attempt, allowed or blocked."""
    __tablename__ = "administration"

    admin_id = db.Column(ID, primary_key=True, default=new_id)
    order_id = db.Column(ID, nullable=False)
    batch_id = db.Column(ID, nullable=True)
    nurse_id = db.Column(ID, nullable=True)
    scanned_patient_id = db.Column(ID, nullable=False)
    scanned_barcode = db.Column(ID, nullable=False)
    result = db.Column(TEXT, nullable=False)         # administered or blocked
    block_reason = db.Column(TEXT, nullable=True)
    at = db.Column(Timestamp, default=now)



class LedgerEntry(BaseModel):
    """Passbook row for a controlled drug at one location (append-only)."""
    __tablename__ = "ledger_entry"

    entry_id = db.Column(ID, primary_key=True, default=new_id)
    product_id = db.Column(ID, db.ForeignKey("product.product_id"), nullable=False)
    location = db.Column(TEXT, nullable=False)
    movement_id = db.Column(ID, db.ForeignKey("movement.movement_id"), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)
    running_balance = db.Column(db.Numeric(12, 2), nullable=False)
    at = db.Column(Timestamp, default=now)


class Handover(BaseModel):
    __tablename__ = "handover"

    handover_id = db.Column(ID, primary_key=True, default=new_id)
    location = db.Column(TEXT, nullable=False)
    staff_1 = db.Column(ID, nullable=False)
    staff_2 = db.Column(ID, nullable=False)
    at = db.Column(Timestamp, default=now)


class StockCount(BaseModel):
    """A physical count of one product at one location (from a handover or a cycle count)."""
    __tablename__ = "stock_count"

    count_id = db.Column(ID, primary_key=True, default=new_id)
    product_id = db.Column(ID, db.ForeignKey("product.product_id"), nullable=False)
    location = db.Column(TEXT, nullable=False)
    expected = db.Column(db.Numeric(12, 2), nullable=False)
    counted = db.Column(db.Numeric(12, 2), nullable=False)
    counted_by = db.Column(TEXT, nullable=False)
    source = db.Column(TEXT, nullable=False)          # handover or cycle_count
    at = db.Column(Timestamp, default=now)


class DiscrepancyCase(BaseModel):
    __tablename__ = "discrepancy_case"

    case_id = db.Column(ID, primary_key=True, default=new_id)
    product_id = db.Column(ID, db.ForeignKey("product.product_id"), nullable=False)
    location = db.Column(TEXT, nullable=False)
    expected = db.Column(db.Numeric(12, 2), nullable=False)
    counted = db.Column(db.Numeric(12, 2), nullable=False)
    variance = db.Column(db.Numeric(12, 2), nullable=False)
    status = db.Column(TEXT, default="open")          # open or closed
    opened_at = db.Column(Timestamp, default=now)
