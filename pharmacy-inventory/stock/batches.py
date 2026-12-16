
from datetime import datetime, date
from zoneinfo import ZoneInfo

batches = []


class BatchManager:

    def __init__(self, batch_list=None):
        if batch_list is None:
            self._batches = batches
        else:
            self._batches = batch_list

    @property
    def batches(self):
        return self._batches

    def add_batch(
        self,
        batch_id,
        product_id,
        lot_number,
        expiry_date,
        quantity_on_hand,
        location
    ):
        for batch in self._batches:
            if batch["batch_id"] == batch_id:
                raise ValueError("Batch ID already exists.")

        try:
            expiry = datetime.strptime(
                expiry_date, "%Y-%m-%d"
            ).date()
        except ValueError:
            raise ValueError("Invalid date format. Use YYYY-MM-DD.")

        if expiry < date.today():
            raise ValueError("Cannot add a batch with an expired date.")

        if quantity_on_hand <= 0:
            raise ValueError("Quantity must be greater than zero.")

        today = date.today()
        days_remaining = (expiry - today).days

        if days_remaining <= 30:
            status = "near_expiry"
        else:
            status = "available"

        batch = {
            "batch_id": batch_id,
            "product_id": product_id,
            "lot_number": lot_number,
            "expiry_date": expiry,
            "quantity_on_hand": quantity_on_hand,
            "location": location,
            "status": status,
            "received_at": datetime.now(ZoneInfo("Asia/Kolkata"))
        }

        self._batches.append(batch)

        return batch

    def view_batches(self):
        return self._batches.copy()


def add_batch(
    batch_id,
    product_id,
    lot_number,
    expiry_date,
    quantity_on_hand,
    location
):
    manager = BatchManager()

    return manager.add_batch(
        batch_id,
        product_id,
        lot_number,
        expiry_date,
        quantity_on_hand,
        location
    )


def view_batches():
    manager = BatchManager()
    return manager.view_batches()
