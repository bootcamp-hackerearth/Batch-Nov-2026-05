
from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, func
from database import Base


class Discrepancy(Base):
    __tablename__ = "discrepancies"

    case_id = Column(String(36), primary_key=True)
    product_id = Column(String(20), ForeignKey("products.product_id"), nullable=False)
    location = Column(String(50), nullable=False)
    ledger = Column(Numeric(10, 2), nullable=False)
    counted = Column(Numeric(10, 2), nullable=False)
    variance = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), nullable=False, default="open")
    opened_at = Column(DateTime, nullable=False, server_default=func.now())
    staff_1 = Column(String(100), nullable=True)
    staff_2 = Column(String(100), nullable=True)
