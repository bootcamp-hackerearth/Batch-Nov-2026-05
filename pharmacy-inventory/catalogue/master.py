
from extensions import db
from models import (
    Product,
    ProductBarcode,
    Batch,
    MedicationOrder,
    ControlledLedger,
    DiscrepancyCase,
    ControlledHandover,
)


class ProductMaster:
    VALID_FORMS = {"tablet", "injection", "syrup", "other"}
    VALID_SYMBOLOGIES = {"GTIN-14", "GS1-128", "local"}
    VALID_SCHEDULES = {"H", "H1", "X"}

    UPDATABLE_FIELDS = {
        "name",
        "form",
        "strength",
        "controlled_schedule",
        "standard_unit",
    }

    @staticmethod
    def product_data(product):
        return {
            "product_id": product.product_id,
            "name": product.name,
            "form": product.form,
            "strength": product.strength,
            "controlled_schedule": product.controlled_schedule,
            "standard_unit": product.standard_unit,
            "barcodes": [
                {
                    "barcode": item.barcode,
                    "symbology": item.symbology,
                }
                for item in product.barcodes
            ],
        }

    @classmethod
    def validate_barcodes(cls, barcodes, product_id=None, allow_existing_same_product=False):
        if not isinstance(barcodes, list) or not barcodes:
            return "At least one barcode is required"

        seen = set()

        for item in barcodes:
            if not isinstance(item, dict):
                return (
                    "Each barcode must be an object containing "
                    "barcode and symbology fields"
                )

            barcode = item.get("barcode")
            symbology = item.get("symbology")

            if not isinstance(barcode, str) or not barcode.strip():
                return "Barcode value is required"

            if not isinstance(symbology, str) or not symbology:
                return "Barcode symbology is required"

            if symbology not in cls.VALID_SYMBOLOGIES:
                return "Invalid barcode symbology"

            if barcode in seen:
                return "Duplicate barcode"

            seen.add(barcode)

            existing = db.session.get(ProductBarcode, barcode)

            if existing and not (allow_existing_same_product and existing.product_id == product_id):
                return "Barcode already exists"

        return None

    @classmethod
    def create_product(cls, data):
        if not isinstance(data, dict):
            return {"status_code": 400, "error": "JSON body is required"}

        required = [
            "product_id",
            "name",
            "form",
            "strength",
            "standard_unit",
            "barcodes",
        ]

        missing = [
            field for field in required
            if field not in data
            or data[field] is None
            or (
                isinstance(data[field], str)
                and not data[field].strip()
            )
        ]

        if missing:
            return {
                "status_code": 400,
                "error": "Required fields missing: " + ", ".join(missing),
            }

        for field in ("product_id", "name", "strength", "standard_unit"):
            if not isinstance(data[field], str):
                return {
                    "status_code": 400,
                    "error": f"{field} must be a string",
                }

        if data["form"] not in cls.VALID_FORMS:
            return {
                "status_code": 400,
                "error": "Invalid product form",
            }

        schedule = data.get("controlled_schedule")

        if schedule == "none":
            schedule = None

        if schedule is not None and (
            not isinstance(schedule, str)
            or schedule not in cls.VALID_SCHEDULES
        ):
            return {
                "status_code": 400,
                "error": "Invalid controlled schedule",
            }

        if db.session.get(Product, data["product_id"]):
            return {
                "status_code": 409,
                "error": "Product already exists",
            }

        error = cls.validate_barcodes(data["barcodes"])

        if error:
            status = 409 if error == "Barcode already exists" else 400
            return {"status_code": status, "error": error}

        try:
            product = Product(
                product_id=data["product_id"],
                name=data["name"],
                form=data["form"],
                strength=data["strength"],
                controlled_schedule=schedule,
                standard_unit=data["standard_unit"],
            )

            db.session.add(product)

            for item in data["barcodes"]:
                db.session.add(
                    ProductBarcode(
                        barcode=item["barcode"],
                        product_id=data["product_id"],
                        symbology=item["symbology"],
                    )
                )

            db.session.commit()

            return {
                "status_code": 201,
                "product": product,
                "result": "created",
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 400,
                "error": "Could not create product",
            }

    @classmethod
    def get_product(cls, product_id):
        product = db.session.get(Product, product_id)

        if not product:
            return {
                "status_code": 404,
                "error": "Product not found",
            }

        return {
            "status_code": 200,
            "product": product,
        }

    @classmethod
    def list_products(cls, form=None, controlled_only=False):
        query = Product.query

        if form is not None:
            if form not in cls.VALID_FORMS:
                return {
                    "status_code": 400,
                    "error": "Invalid product form",
                }

            query = query.filter_by(form=form)

        if controlled_only:
            query = query.filter(
                Product.controlled_schedule.isnot(None)
            )

        products = query.order_by(Product.product_id).all()

        return {
            "status_code": 200,
            "products": products,
        }

    @classmethod
    def update_product(cls, product_id, data):
        product = db.session.get(Product, product_id)

        if not product:
            return {
                "status_code": 404,
                "error": "Product not found",
            }

        if not isinstance(data, dict) or not data:
            return {
                "status_code": 400,
                "error": "JSON body is required",
            }

        allowed = cls.UPDATABLE_FIELDS | {"barcodes"}
        invalid = set(data) - allowed

        if invalid:
            return {
                "status_code": 400,
                "error": "Invalid fields: " + ", ".join(sorted(invalid)),
            }

        for field in ("name", "strength", "standard_unit"):
            if field in data and (
                not isinstance(data[field], str)
                or not data[field].strip()
            ):
                return {
                    "status_code": 400,
                    "error": f"{field} cannot be empty",
                }

        if "form" in data:
            if (
                not isinstance(data["form"], str)
                or data["form"] not in cls.VALID_FORMS
            ):
                return {
                    "status_code": 400,
                    "error": "Invalid product form",
                }

        if "controlled_schedule" in data:
            schedule = data["controlled_schedule"]

            if schedule == "none":
                data["controlled_schedule"] = None
            elif schedule is not None and (
                not isinstance(schedule, str)
                or schedule not in cls.VALID_SCHEDULES
            ):
                return {
                    "status_code": 400,
                    "error": "Invalid controlled schedule",
                }

        if "barcodes" in data:
            error = cls.validate_barcodes(data["barcodes"],product_id=product_id,allow_existing_same_product=True,)

            if error:
                status = 409 if error == "Barcode already exists" else 400
                return {
                    "status_code": status,
                    "error": error,
                }

        try:
            for field in cls.UPDATABLE_FIELDS:
                if field in data:
                    setattr(product, field, data[field])

            if "barcodes" in data:
                ProductBarcode.query.filter_by(
                    product_id=product_id
                ).delete()

                for item in data["barcodes"]:
                    db.session.add(
                        ProductBarcode(
                            barcode=item["barcode"],
                            product_id=product_id,
                            symbology=item["symbology"],
                        )
                    )

            db.session.commit()

            return {
                "status_code": 200,
                "product": product,
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 400,
                "error": "Could not update product",
            }

    @classmethod
    def add_barcode(cls, product_id, barcode, symbology="local"):
        product = db.session.get(Product, product_id)

        if not product:
            return {
                "status_code": 404,
                "error": "Product not found",
            }

        error = cls.validate_barcodes(
            [{"barcode": barcode, "symbology": symbology}],
            product_id=product_id,
        )

        if error:
            status = 409 if error == "Barcode already exists" else 400
            return {
                "status_code": status,
                "error": error,
            }

        try:
            mapping = ProductBarcode(
                barcode=barcode,
                product_id=product_id,
                symbology=symbology,
            )

            db.session.add(mapping)
            db.session.commit()

            return {
                "status_code": 201,
                "mapping": mapping,
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 400,
                "error": "Could not add barcode",
            }

    @classmethod
    def lookup_by_barcode(cls, barcode):
        mapping = db.session.get(ProductBarcode, barcode)

        if not mapping:
            return {
                "status_code": 404,
                "error": "Barcode not found",
            }

        return {
            "status_code": 200,
            "product": mapping.product,
            "mapping": mapping,
        }

    @classmethod
    def delete_product(cls, product_id):
        product = db.session.get(Product, product_id)

        if not product:
            return {
                "status_code": 404,
                "error": "Product not found",
            }

        references = [
            Batch.query.filter_by(product_id=product_id).first(),
            MedicationOrder.query.filter_by(product_id=product_id).first(),
            ControlledLedger.query.filter_by(product_id=product_id).first(),
            DiscrepancyCase.query.filter_by(product_id=product_id).first(),
            ControlledHandover.query.filter_by(product_id=product_id).first(),
        ]

        if any(references):
            return {
                "status_code": 409,
                "error": "Product is in use and cannot be deleted",
            }

        try:
            ProductBarcode.query.filter_by(
                product_id=product_id
            ).delete()

            db.session.delete(product)
            db.session.commit()

            return {
                "status_code": 200,
                "message": "Product deleted successfully",
            }

        except Exception:
            db.session.rollback()
            return {
                "status_code": 400,
                "error": "Could not delete product",
            }
