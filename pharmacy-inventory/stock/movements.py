
from dataclasses import dataclass
from datetime import datetime
from stock.batches import batches


@dataclass
class Movement:
    movement_id: str
    batch_id: str
    product_id: str
    movement_type: str
    quantity: int
    reason: str
    at: str

    def to_dict(self):
        return {
            "movement_id": self.movement_id,
            "batch_id": self.batch_id,
            "product_id": self.product_id,
            "type": self.movement_type,
            "quantity": self.quantity,
            "reason": self.reason,
            "at": self.at,
        }


movements = []


def record_movement(batch_id, product_id, movement_type, quantity_on_hand, reason):
    movement = Movement(
        movement_id="M" + str(len(movements) + 1).zfill(3),
        batch_id=batch_id,
        product_id=product_id,
        movement_type=movement_type,
        quantity=quantity_on_hand,
        reason=reason,
        at=datetime.now().isoformat()
    ).to_dict()

    movements.append(movement)


def issue_stock(batch_id, quantity_on_hand):

    for batch in batches:

        if batch["batch_id"] == batch_id:

            if quantity_on_hand <= 0:
                print("Quantity must be greater than zero.")
                return

            if batch["status"] != "available":
                print("Batch is not available.")
                return

            if batch["quantity_on_hand"] < quantity_on_hand:
                print("Insufficient stock.")
                return

            batch["quantity_on_hand"] -= quantity_on_hand

            if batch["quantity_on_hand"] == 0:
                batch["status"] = "empty"

            record_movement(
                batch_id,
                batch["product_id"],
                "issue",
                -quantity_on_hand,
                "Stock issued"
            )

            print("Stock issued successfully.")
            return

    print("Batch not found.")


def view_movements():

    if not movements:
        print("No stock movements available.")
        return

    for movement in movements:
        print("-------------------------")
        print("Movement ID:", movement["movement_id"])
        print("Batch ID:", movement["batch_id"])
        print("Product ID:", movement["product_id"])
        print("Type:", movement["type"])
        print("Quantity:", movement["quantity"])
        print("Reason:", movement["reason"])
        print("Date:", movement["at"])
