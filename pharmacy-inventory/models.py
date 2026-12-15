"""
Section 13: OOP Data Models (HC-CP-05)

Provides dataclass-based domain models with validation and dict serialization
matching the Pharmacy Inventory data model specification.
"""

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from zoneinfo import ZoneInfo
import uuid

INDIA_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _now_iso() -> str:
    return datetime.now(INDIA_TIMEZONE).isoformat()


def _new_uuid() -> str:
    return str(uuid.uuid4())


@dataclass
class BaseModel:
    """Base class providing dict serialization and deserialization."""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict):
        return cls(**raw)


@dataclass
class Product(BaseModel):
    product_id: str
    name: str
    form: str
    strength: str
    standard_unit: str
    controlled_schedule: Optional[str] = None
    barcodes: list[str] = field(default_factory=list)


@dataclass
class ProductBarcode(BaseModel):
    barcode: str
    product_id: str
    symbology: str = "local"


@dataclass
class Batch(BaseModel):
    product_id: str
    lot_number: str
    expiry_date: date | str
    quantity_on_hand: Decimal | int | float
    location: str
    status: str = "available"
    batch_id: str = field(default_factory=_new_uuid)
    received_at: datetime | str = field(default_factory=_now_iso)


@dataclass
class Movement(BaseModel):
    batch_id: str
    type: str
    quantity: Decimal | int | float
    actor_id: str
    order_id: Optional[str] = None
    movement_id: str = field(default_factory=_new_uuid)
    at: str = field(default_factory=_now_iso)


@dataclass
class MedicationOrder(BaseModel):
    order_id: str
    patient_id: str
    product_id: str
    dose: Decimal | int | float
    unit: str
    route: str
    scheduled_time: str
    status: str = "active"


@dataclass
class Administration(BaseModel):
    order_id: str
    scanned_patient_id: str
    scanned_barcode: str
    result: str
    batch_id: Optional[str] = None
    block_reason: Optional[str] = None
    admin_id: str = field(default_factory=_new_uuid)
    at: str = field(default_factory=_now_iso)


@dataclass
class ControlledLedgerEntry(BaseModel):
    product_id: str
    location: str
    movement_id: str
    running_balance: Decimal | int | float
    entry_id: str = field(default_factory=_new_uuid)


@dataclass
class DiscrepancyCase(BaseModel):
    product_id: str
    location: str
    expected: Decimal | int | float
    counted: Decimal | int | float
    status: str = "open"
    case_id: str = field(default_factory=_new_uuid)
    opened_at: str = field(default_factory=_now_iso)
