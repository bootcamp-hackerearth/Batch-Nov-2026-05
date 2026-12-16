from sqlalchemy import Column, String, ForeignKey
from database import Base

class ProductBarcode(Base):
    __tablename__ = "product_barcodes"

    barcode = Column(String(100), primary_key=True)
    product_id = Column(String(20), ForeignKey("products.product_id"), nullable=False)
    symbology = Column(String(30), default="local")
