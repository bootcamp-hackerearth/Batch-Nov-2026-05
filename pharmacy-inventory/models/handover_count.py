
from sqlalchemy import Column, String, Numeric, ForeignKey
from database import Base


class HandoverCount(Base):
    __tablename__ = "handover_counts"

    handover_id = Column(
        String(36),
        ForeignKey("controlled_handovers.handover_id"),
        primary_key=True
    )

    product_id = Column(
        String(20),
        ForeignKey("products.product_id"),
        primary_key=True
    )

    counted = Column(Numeric(10, 2), nullable=False)
