"""Section 13 SQLAlchemy ORM Data Models for Pharmacy Inventory (HC-CP-05)."""

import uuid
from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from db import Base


def _uuid_str():
    return str(uuid.uuid4())


class Product(Base):
    """product: Product master."""

    __tablename__ = "product"

    product_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    form: Mapped[str] = mapped_column(Text, nullable=False)
    strength: Mapped[str] = mapped_column(Text, nullable=False)
    controlled_schedule: Mapped[str | None] = mapped_column(Text, nullable=True)
    standard_unit: Mapped[str] = mapped_column(Text, nullable=False)


class ProductBarcode(Base):
    """product_barcode: Barcodes per product."""

    __tablename__ = "product_barcode"

    barcode: Mapped[str] = mapped_column(String(64), primary_key=True)
    product_id: Mapped[str] = mapped_column(String(64), ForeignKey("product.product_id"), nullable=False)
    symbology: Mapped[str] = mapped_column(Text, nullable=False)  # GTIN-14, GS1-128, local


class Batch(Base):
    """batch: Stock batches."""

    __tablename__ = "batch"

    batch_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid_str)
    product_id: Mapped[str] = mapped_column(String(64), ForeignKey("product.product_id"), nullable=False)
    lot_number: Mapped[str] = mapped_column(Text, nullable=False)
    expiry_date: Mapped[object] = mapped_column(Date, nullable=False)
    quantity_on_hand: Mapped[object] = mapped_column(Numeric(12, 2), nullable=False)
    location: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="available")


class Movement(Base):
    """movement: Append-only stock movements."""

    __tablename__ = "movement"

    movement_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid_str)
    batch_id: Mapped[str] = mapped_column(String(64), ForeignKey("batch.batch_id"), nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[object] = mapped_column(Numeric(12, 2), nullable=False)
    order_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[str] = mapped_column(Text, nullable=False)
    at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)


class MedicationOrder(Base):
    """medication_order: Orders from the EHR."""

    __tablename__ = "medication_order"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(Text, nullable=False)
    product_id: Mapped[str] = mapped_column(Text, nullable=False)
    dose: Mapped[object] = mapped_column(Numeric(10, 2), nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    route: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_time: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")


class Administration(Base):
    """administration: Bedside administrations."""

    __tablename__ = "administration"

    admin_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid_str)
    order_id: Mapped[str] = mapped_column(String(64), ForeignKey("medication_order.order_id"), nullable=False)
    batch_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("batch.batch_id"), nullable=True)
    scanned_patient_id: Mapped[str] = mapped_column(Text, nullable=False)
    scanned_barcode: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[str] = mapped_column(Text, nullable=False)
    block_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)


class ControlledLedger(Base):
    """controlled_ledger: Controlled substance balances."""

    __tablename__ = "controlled_ledger"

    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid_str)
    product_id: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(Text, nullable=False)
    movement_id: Mapped[str] = mapped_column(String(64), ForeignKey("movement.movement_id"), nullable=False)
    running_balance: Mapped[object] = mapped_column(Numeric(12, 2), nullable=False)


class DiscrepancyCase(Base):
    """discrepancy_case: Variances to investigate."""

    __tablename__ = "discrepancy_case"

    case_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid_str)
    product_id: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[object] = mapped_column(Numeric(12, 2), nullable=False)
    counted: Mapped[object] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="open")
    opened_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
