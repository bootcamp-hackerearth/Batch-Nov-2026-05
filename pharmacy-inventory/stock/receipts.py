from stock.batches import add_batch, batches
from stock.movements import record_movement, movements
from controlled.ledger import record_movement_in_ledger


def receive_stock(data, product_id, lot_number, expiry_date, quantity_on_hand, location):

    product_exists = any(
        product["product_id"] == product_id
        for product in data["products"]
    )

    if not product_exists:
        raise ValueError("Product ID does not exist.")

    batch_id = "B" + str(len(batches) + 1).zfill(3)

    batch = add_batch(
        batch_id,
        product_id,
        lot_number,
        expiry_date,
        quantity_on_hand,
        location
    )

    record_movement(
        batch_id,
        product_id,
        "receive",
        quantity_on_hand,
        "Stock received"
    )
    record_movement_in_ledger(data, movements[-1])

    return batch