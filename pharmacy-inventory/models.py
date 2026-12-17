
from extensions import db


class Product(db.Model):
    __tablename__ = "product"

    product_id = db.Column(db.String(20), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    form = db.Column(db.String(30), nullable=False)
    strength = db.Column(db.String(50), nullable=False)
    controlled_schedule = db.Column(db.String(20))
    standard_unit = db.Column(db.String(30), nullable=False)

    barcodes = db.relationship("ProductBarcode", back_populates="product")
    batches = db.relationship("Batch", back_populates="product")
    orders = db.relationship("MedicationOrder", back_populates="product")
    ledger_entries = db.relationship("ControlledLedger", back_populates="product")
    discrepancies = db.relationship("DiscrepancyCase", back_populates="product")


class ProductBarcode(db.Model):
    __tablename__ = "product_barcode"

    barcode = db.Column(db.String(100), primary_key=True)
    product_id = db.Column(
        db.String(20), db.ForeignKey("product.product_id"), nullable=False
    )
    symbology = db.Column(db.String(20), nullable=False)

    product = db.relationship("Product", back_populates="barcodes")


class Batch(db.Model):
    __tablename__ = "batch"

    batch_id = db.Column(db.String(36), primary_key=True)
    product_id = db.Column(
        db.String(20), db.ForeignKey("product.product_id"), nullable=False
    )
    lot_number = db.Column(db.String(50), nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    quantity_on_hand = db.Column(db.Numeric(12, 2), nullable=False)
    location = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    received_at = db.Column(
        db.TIMESTAMP, nullable=False, server_default=db.func.current_timestamp()
    )

    product = db.relationship("Product", back_populates="batches")
    movements = db.relationship("Movement", back_populates="batch")
    administrations = db.relationship("Administration", back_populates="batch")


class MedicationOrder(db.Model):
    __tablename__ = "medication_order"

    order_id = db.Column(db.String(30), primary_key=True)
    patient_id = db.Column(db.String(30), nullable=False)
    product_id = db.Column(
        db.String(20), db.ForeignKey("product.product_id"), nullable=False
    )
    dose = db.Column(db.Numeric(10, 2), nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    route = db.Column(db.String(30), nullable=False)
    scheduled_time = db.Column(db.TIMESTAMP, nullable=False)
    status = db.Column(
        db.String(20), nullable=False, server_default="active"
    )

    product = db.relationship("Product", back_populates="orders")
    movements = db.relationship("Movement", back_populates="order")
    administrations = db.relationship("Administration", back_populates="order")


class Movement(db.Model):
    __tablename__ = "movement"

    movement_id = db.Column(db.String(36), primary_key=True)
    batch_id = db.Column(
        db.String(36), db.ForeignKey("batch.batch_id"), nullable=False
    )
    type = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False)
    order_id = db.Column(
        db.String(30), db.ForeignKey("medication_order.order_id")
    )
    actor_id = db.Column(db.String(50), nullable=False)
    at = db.Column(
        db.TIMESTAMP, nullable=False, server_default=db.func.current_timestamp()
    )
    reason = db.Column(db.String(255))

    batch = db.relationship("Batch", back_populates="movements")
    order = db.relationship("MedicationOrder", back_populates="movements")
    ledger_entry = db.relationship(
        "ControlledLedger", back_populates="movement", uselist=False
    )


class Administration(db.Model):
    __tablename__ = "administration"

    admin_id = db.Column(db.String(36), primary_key=True)
    order_id = db.Column(
        db.String(30), db.ForeignKey("medication_order.order_id"), nullable=False
    )
    batch_id = db.Column(
        db.String(36), db.ForeignKey("batch.batch_id"), nullable=True
    )
    scanned_patient_id = db.Column(db.String(30), nullable=False)
    scanned_barcode = db.Column(db.String(100), nullable=False)
    result = db.Column(db.String(20), nullable=False)
    block_reason = db.Column(db.String(255))
    at = db.Column(
        db.TIMESTAMP, nullable=False, server_default=db.func.current_timestamp()
    )

    order = db.relationship("MedicationOrder", back_populates="administrations")
    batch = db.relationship("Batch", back_populates="administrations")


class ControlledLedger(db.Model):
    __tablename__ = "controlled_ledger"

    entry_id = db.Column(db.String(36), primary_key=True)
    product_id = db.Column(
        db.String(20), db.ForeignKey("product.product_id"), nullable=False
    )
    location = db.Column(db.String(50), nullable=False)
    movement_id = db.Column(
        db.String(36), db.ForeignKey("movement.movement_id"),
        nullable=False, unique=True
    )
    running_balance = db.Column(db.Numeric(12, 2), nullable=False)

    product = db.relationship("Product", back_populates="ledger_entries")
    movement = db.relationship("Movement", back_populates="ledger_entry")


class DiscrepancyCase(db.Model):
    __tablename__ = "discrepancy_case"

    case_id = db.Column(db.String(36), primary_key=True)
    product_id = db.Column(
        db.String(20), db.ForeignKey("product.product_id"), nullable=False
    )
    location = db.Column(db.String(50), nullable=False)
    expected = db.Column(db.Numeric(12, 2), nullable=False)
    counted = db.Column(db.Numeric(12, 2), nullable=False)
    status = db.Column(
        db.String(20), nullable=False, server_default="open"
    )
    opened_at = db.Column(
        db.TIMESTAMP, nullable=False, server_default=db.func.current_timestamp()
    )

    product = db.relationship("Product", back_populates="discrepancies")


class ControlledHandover(db.Model):
    __tablename__ = "controlled_handover"

    handover_id = db.Column(db.String(36), primary_key=True)
    product_id = db.Column(
        db.String(20), db.ForeignKey("product.product_id"), nullable=False
    )
    location = db.Column(db.String(50), nullable=False)
    staff_1 = db.Column(db.String(50), nullable=False)
    staff_2 = db.Column(db.String(50), nullable=False)
    expected = db.Column(db.Numeric(12, 2), nullable=False)
    counted = db.Column(db.Numeric(12, 2), nullable=False)
    variance = db.Column(db.Numeric(12, 2), nullable=False)
    at = db.Column(
        db.TIMESTAMP, nullable=False, server_default=db.func.current_timestamp()
    )
