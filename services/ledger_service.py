"""
F-06: Controlled substance ledger and shift handover.

The ledger is a passbook kept per controlled product and location.
Every movement of a controlled drug adds one row with the new running balance.
"""

from decimal import Decimal

from sqlalchemy import func

from database import db
from errors import Invalid
from models import (Batch, DiscrepancyCase, Handover, LedgerEntry, Product,
                    StockCount)


class LedgerService:

    def balance(self, product_id, location):
        """
        Current balance = total of all ledger quantities for this drug and place.
        (+20 received, -2 dispensed -> 18). It always equals the newest
        running_balance, and does not depend on rows being in time order.
        """
        total = (db.session.query(func.sum(LedgerEntry.quantity))
                 .filter_by(product_id=product_id, location=location)
                 .scalar())
        return Decimal(str(total)) if total is not None else Decimal("0")

    def record(self, movement):
        """
        Call this after saving any movement. If the drug is controlled it adds
        a ledger row, otherwise it does nothing. Does not commit; the caller does.
        """
        batch = db.session.get(Batch, movement.batch_id)
        product = db.session.get(Product, batch.product_id)
        if not product.is_controlled():
            return None

        new_balance = self.balance(product.product_id, batch.location) + Decimal(str(movement.quantity))
        if new_balance < 0:
            raise Invalid(f"ledger balance for {product.product_id} at {batch.location} cannot go below 0")

        entry = LedgerEntry(product_id=product.product_id, location=batch.location,
                            movement_id=movement.movement_id, quantity=movement.quantity,
                            running_balance=new_balance, at=movement.at)
        db.session.add(entry)
        db.session.flush()   # so the next balance() call in the same request sees this row
        return entry

    def handover(self, location, counts, staff_1, staff_2):
        """
        Shift change count for controlled drugs.
        counts = [{"product_id": "P005", "counted": 18}, ...]
        Returns the list of discrepancy cases opened (empty if all matched).
        """
        staff_1 = (staff_1 or "").strip()
        staff_2 = (staff_2 or "").strip()

       
        if not staff_1 or not staff_2:
            raise Invalid("two staff members are required")
        if staff_1 == staff_2:
            raise Invalid("same person for both staff")
        if not counts:
            raise Invalid("no counts given")

        # check everything first so a bad row saves nothing
        for c in counts:
            product = db.session.get(Product, c.get("product_id"))
            if product is None or not product.is_controlled():
                raise Invalid(f"{c.get('product_id')} is not a controlled product")
            if c.get("counted") is None or Decimal(str(c["counted"])) < 0:
                raise Invalid(f"invalid count for {c.get('product_id')}")

        db.session.add(Handover(location=location, staff_1=staff_1, staff_2=staff_2))

        cases = []
        for c in counts:
            expected = self.balance(c["product_id"], location)
            counted = Decimal(str(c["counted"]))
            db.session.add(StockCount(product_id=c["product_id"], location=location,
                                      expected=expected, counted=counted,
                                      counted_by=f"{staff_1},{staff_2}", source="handover"))
            case = self.open_case_if_needed(c["product_id"], location, expected, counted)
            if case:
                cases.append(case)

        db.session.commit()
        return cases

    def open_case_if_needed(self, product_id, location, expected, counted):
        """R-05: any difference for a controlled drug opens a discrepancy case (T-05)."""
        variance = counted - expected
        if variance == 0:
            return None
        case = DiscrepancyCase(product_id=product_id, location=location,
                               expected=expected, counted=counted, variance=variance)
        db.session.add(case)
        return case
