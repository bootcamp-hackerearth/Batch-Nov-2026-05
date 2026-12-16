
from datetime import datetime
from stock.batches import batches

movements = []


class StockMovementManager:

    def __init__(self, batch_list=None, movement_list=None):
        self._batches = batches if batch_list is None else batch_list
        self._movements = movements if movement_list is None else movement_list

    def record_movement(
        self,
        batch_id,
        product_id,
        movement_type,
        quantity_on_hand,
        reason,
        actor_id="SYSTEM"
    ):
        movement = {
            "movement_id": "M" + str(len(self._movements) + 1).zfill(3),
            "batch_id": batch_id,
            "product_id": product_id,
            "type": movement_type,
            "quantity": quantity_on_hand,
            "reason": reason,
            "actor_id": actor_id,
            "at": datetime.now().isoformat()
        }

        self._movements.append(movement)

        return movement

    def issue_stock(self, batch_id, quantity_on_hand):

        for batch in self._batches:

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

                self.record_movement(
                    batch_id,
                    batch["product_id"],
                    "issue",
                    -quantity_on_hand,
                    "Stock issued"
                )

                print("Stock issued successfully.")
                return

        print("Batch not found.")

    def view_movements(self):

        if not self._movements:
            print("No stock movements available.")
            return

        for movement in self._movements:
            print("-------------------------")
            print("Movement ID:", movement["movement_id"])
            print("Batch ID:", movement["batch_id"])
            print("Product ID:", movement["product_id"])
            print("Type:", movement["type"])
            print("Quantity:", movement["quantity"])
            print("Reason:", movement["reason"])
            print("Actor ID:", movement.get("actor_id", "SYSTEM"))
            print("Date:", movement["at"])


def record_movement(
    batch_id,
    product_id,
    movement_type,
    quantity_on_hand,
    reason,
    actor_id="SYSTEM"
):
    manager = StockMovementManager()

    return manager.record_movement(
        batch_id,
        product_id,
        movement_type,
        quantity_on_hand,
        reason,
        actor_id
    )


def issue_stock(batch_id, quantity_on_hand):
    manager = StockMovementManager()
    return manager.issue_stock(batch_id, quantity_on_hand)


def view_movements():
    manager = StockMovementManager()
    return manager.view_movements()
