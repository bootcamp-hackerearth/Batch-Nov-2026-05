from sqlalchemy import Column, String, Integer, Date, DateTime, Text, ForeignKey, func
from database import Base

class Batch(Base):
    __tablename__ = "batches"

    batch_id = Column(String(20), primary_key=True)
    product_id = Column(String(20), ForeignKey("products.product_id"), nullable=False)
    lot_number = Column(String(50), nullable=False)
    expiry_date = Column(Date, nullable=False)
    quantity_on_hand = Column(Integer, nullable=False)
    location = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False, default="available")
    received_at = Column(DateTime, nullable=False, server_default=func.now())
    note = Column(Text, nullable=True)
