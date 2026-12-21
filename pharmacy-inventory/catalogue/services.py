from catalogue.master import (
    create_product,
    get_product,
    list_products,
    update_product,
    delete_product,
    add_barcode,
    lookup_by_barcode
)


class ProductCatalog:

    def __init__(self, data):
        self._data = data

    def create_product(
        self,
        product_id,
        name,
        form,
        strength,
        standard_unit,
        controlled_schedule=None,
        barcodes=None
    ):
        return create_product(
            self._data,
            product_id,
            name,
            form,
            strength,
            standard_unit,
            controlled_schedule,
            barcodes
        )

    def get_product(self, product_id):
        return get_product(self._data, product_id)

    def list_products(self, form=None, controlled_only=False):
        return list_products(
            self._data,
            form,
            controlled_only
        )

    def update_product(self, product_id, **fields):
        return update_product(
            self._data,
            product_id,
            **fields
        )
    def delete_product(self, product_id):
        return delete_product(self._data, product_id)

    def add_barcode(self, product_id, barcode, symbology="local"):
        return add_barcode(
            self._data,
            product_id,
            barcode,
            symbology
        )

    def lookup_by_barcode(self, barcode):
        return lookup_by_barcode(
            self._data,
            barcode
        )
