"""F-01: Product master - add, read, update products and their barcodes."""

from database import db
from errors import Conflict, Invalid, NotFound
from models import Product, ProductBarcode


class ProductService:

    UPDATABLE_FIELDS = ("name", "form", "strength", "controlled_schedule",
                        "standard_unit", "reorder_level")

    def create(self, product_id, name, form, strength, standard_unit,
               controlled_schedule=None, barcodes=None, reorder_level=0):
        # every text field must be filled in
        for field, value in {"product_id": product_id, "name": name, "form": form,
                             "strength": strength, "standard_unit": standard_unit}.items():
            if not value or not str(value).strip():
                raise Invalid(f"{field} is required")

        form = form.strip().lower()
        if form not in Product.VALID_FORMS:
            raise Invalid("form must be tablet, injection, syrup or other")

        if db.session.get(Product, product_id):
            raise Conflict("product_id already exists")

        product = Product(product_id=product_id.strip(), name=name.strip(), form=form,
                          strength=strength.strip(), standard_unit=standard_unit.strip(),
                          controlled_schedule=controlled_schedule,
                          reorder_level=reorder_level)
        db.session.add(product)

        # barcodes can be plain text or {"barcode": ..., "symbology": ...}
        for item in barcodes or []:
            if isinstance(item, str):
                self._add_barcode(product.product_id, item, "local")
            else:
                self._add_barcode(product.product_id, item.get("barcode"),
                                  item.get("symbology", "local"))

        db.session.commit()
        return product

    def get(self, product_id):
        product = db.session.get(Product, product_id)
        if product is None:
            raise NotFound("product not found")
        return product

    def list(self, controlled_only=False):
        products = Product.query.order_by(Product.product_id).all()
        if controlled_only:
            products = [p for p in products if p.is_controlled()]
        return products

    def update(self, product_id, **fields):
        product = self.get(product_id)
        for field, value in fields.items():
            if field not in self.UPDATABLE_FIELDS:
                raise Invalid(f"{field} cannot be changed")
            if field == "form":
                value = str(value).strip().lower()
                if value not in Product.VALID_FORMS:
                    raise Invalid("form must be tablet, injection, syrup or other")
            setattr(product, field, value)
        db.session.commit()
        return product

    def add_barcode(self, product_id, barcode, symbology="local"):
        self.get(product_id)
        mapping = self._add_barcode(product_id, barcode, symbology)
        db.session.commit()
        return mapping

    def find_by_barcode(self, barcode):
        """Scanned barcode -> Product, or None if we don't know it."""
        mapping = db.session.get(ProductBarcode, barcode)
        return mapping.product if mapping else None

    # ----- private helper -----

    def _add_barcode(self, product_id, barcode, symbology):
        if not barcode or not str(barcode).strip():
            raise Invalid("barcode is required")
        if symbology not in ProductBarcode.VALID_SYMBOLOGIES:
            raise Invalid("symbology must be GTIN-14, GS1-128 or local")
        # one barcode must never point to two products (patient safety)
        if db.session.get(ProductBarcode, barcode):
            raise Conflict("barcode already used")
        mapping = ProductBarcode(barcode=barcode, product_id=product_id, symbology=symbology)
        db.session.add(mapping)
        return mapping
