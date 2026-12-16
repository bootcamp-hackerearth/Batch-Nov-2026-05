
from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, func
from database import Base


class ControlledLedger(Base):
    __tablename__ = "controlled_ledger"

    entry_id = Column(String(36), primary_key=True)
    product_id = Column(String(20), ForeignKey("products.product_id"), nullable=False)
    location = Column(String(50), nullable=False)
    movement_id = Column(String(20), ForeignKey("stock_movements.movement_id"), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)
    running_balance = Column(Numeric(10, 2), nullable=False)
    entry_time = Column(DateTime, nullable=False, server_default=func.now())
