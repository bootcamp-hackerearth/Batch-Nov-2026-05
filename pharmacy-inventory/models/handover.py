from sqlalchemy import Column, String, Integer, DateTime
from database import Base

class ControlledHandover(Base):
    __tablename__ = "controlled_handovers"

    handover_id = Column(String(36), primary_key=True)
    location = Column(String(50), nullable=False)
    staff_1 = Column(String(100), nullable=False)
    staff_2 = Column(String(100), nullable=False)
    handover_time = Column(DateTime, nullable=False)
    discrepancy_count = Column(Integer, nullable=False, default=0)
