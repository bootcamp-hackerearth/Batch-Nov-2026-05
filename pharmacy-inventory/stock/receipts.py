
from stock.batches import BatchManager
from stock.movements import StockMovementManager
from controlled.ledger import ControlledDrugLedger


class StockReceiptService:

    def __init__(self, batch_manager, movement_manager, ledger_service):
        self.batch_manager = batch_manager
        self.movement_manager = movement_manager
        self.ledger_service = ledger_service

    def receive_stock(
        self,
        data,
        product_id,
        lot_number,
        expiry_date,
        quantity_on_hand,
        location
    ):

        product_exists = any(
            product["product_id"] == product_id
            for product in data["products"]
        )

        if not product_exists:
            raise ValueError("Product ID does not exist.")

        batch_id = "B" + str(
            len(self.batch_manager.batches) + 1
        ).zfill(3)

        batch = self.batch_manager.add_batch(
            batch_id,
            product_id,
            lot_number,
            expiry_date,
            quantity_on_hand,
            location
        )

        movement = self.movement_manager.record_movement(
            batch_id,
            product_id,
            "receive",
            quantity_on_hand,
            "Stock received"
        )

        self.ledger_service.record_movement_in_ledger(
            data, movement
        )

        return batch


# Backward compatibility function

def receive_stock(
    data,
    product_id,
    lot_number,
    expiry_date,
    quantity_on_hand,
    location
):

    batch_manager = BatchManager(data["batches"])

    movement_manager = StockMovementManager(
        data["batches"],
        data["movements"]
    )

    ledger_service = ControlledDrugLedger()

    service = StockReceiptService(
        batch_manager,
        movement_manager,
        ledger_service
    )

    return service.receive_stock(
        data,
        product_id,
        lot_number,
        expiry_date,
        quantity_on_hand,
        location
    )
