from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey
from database import Base

class MedicationOrder(Base):
    __tablename__ = "medication_orders"

    order_id = Column(String(30), primary_key=True)
    patient_id = Column(String(30), nullable=False)
    product_id = Column(String(20), ForeignKey("products.product_id"), nullable=False)
    dose = Column(Numeric(10, 2), nullable=False)
    unit = Column(String(20), nullable=False)
    route = Column(String(30), nullable=False)
    scheduled_time = Column(DateTime, nullable=False)
    status = Column(String(20), nullable=False, default="active")
