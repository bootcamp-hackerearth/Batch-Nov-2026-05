
from stock.batches import add_batch, batches
def receive_stock(product_id, lot_number, expiry_date, quantity_on_hand, location):

    batch_id = "B" + str(len(batches) + 1).zfill(3)

    add_batch(
        batch_id,
        product_id,
        lot_number,
        expiry_date,
        quantity_on_hand,
        location
    )
