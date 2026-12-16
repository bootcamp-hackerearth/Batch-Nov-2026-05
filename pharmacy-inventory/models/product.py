from sqlalchemy import Column, String
from database import Base

class Product(Base):
    __tablename__ = "products"

    product_id = Column(String(20), primary_key=True)
    name = Column(String(100), nullable=False)
    form = Column(String(30), nullable=False)
    strength = Column(String(30), nullable=False)
    standard_unit = Column(String(20), nullable=False)
    controlled_schedule = Column(String(10), default="none")
