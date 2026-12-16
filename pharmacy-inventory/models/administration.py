from sqlalchemy import Column, String, DateTime, ForeignKey
from database import Base

class Administration(Base):
    __tablename__ = "administrations"

    admin_id = Column(String(36), primary_key=True)
    order_id = Column(String(30), ForeignKey("medication_orders.order_id"), nullable=False)
    batch_id = Column(String(20), ForeignKey("batches.batch_id"), nullable=True)
    scanned_patient_id = Column(String(30), nullable=False)
    scanned_barcode = Column(String(100), nullable=False)
    result = Column(String(20), nullable=False)
    block_reason = Column(String(100), nullable=True)
    administered_at = Column(DateTime, nullable=False)
