
from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, func
from database import Base


class StockMovement(Base):
    __tablename__ = "stock_movements"

    movement_id = Column(String(20), primary_key=True)

    batch_id = Column(
        String(20),
        ForeignKey("batches.batch_id"),
        nullable=False
    )

    product_id = Column(
        String(20),
        ForeignKey("products.product_id"),
        nullable=False
    )

    movement_type = Column(String(30), nullable=False)

    quantity = Column(Numeric(10, 2), nullable=False)

    reason = Column(String(255), nullable=True)

    order_id = Column(
        String(30),
        ForeignKey("medication_orders.order_id"),
        nullable=True
    )

    actor_id = Column(String(50), nullable=False)

    movement_time = Column(
        DateTime,
        nullable=False,
        server_default=func.now()
    )
