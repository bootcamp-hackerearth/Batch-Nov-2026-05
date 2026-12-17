"""
F-07: Reconciliation and cycle counts.

Expected stock comes from:
  - the ledger, for controlled drugs
  - the batches (sum of quantity_on_hand), for every other drug

A cycle count records a physical count for ANY drug. The daily report
compares expected with the latest count of that day.
Any controlled variance above 0 is always reported and opens a case (R-05).
"""

from datetime import datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func

from clock import to_date, today
from database import db
from errors import Invalid
from models import Batch, Product, StockCount
from services.ledger_service import LedgerService


class ReconciliationService:

    def __init__(self, ledger=None):
        self.ledger = ledger or LedgerService()

    def expected(self, product, location):
        if product.is_controlled():
            return self.ledger.balance(product.product_id, location)
        total = (db.session.query(func.sum(Batch.quantity_on_hand))
                 .filter(Batch.product_id == product.product_id,
                         Batch.location == location,
                         Batch.status != "quarantined")
                 .scalar())
        return Decimal(str(total)) if total is not None else Decimal("0")

    def cycle_count(self, location, counts, counted_by):
        """Physical count of any products at one location (FR-04 cycle count)."""
        if not counted_by or not str(counted_by).strip():
            raise Invalid("counted_by is required")
        if not counts:
            raise Invalid("no counts given")

        results = []
        for c in counts:
            product = db.session.get(Product, c.get("product_id"))
            if product is None:
                raise Invalid(f"unknown product {c.get('product_id')}")
            counted = Decimal(str(c.get("counted", -1)))
            if counted < 0:
                raise Invalid(f"invalid count for {product.product_id}")

            expected = self.expected(product, location)
            db.session.add(StockCount(product_id=product.product_id, location=location,
                                      expected=expected, counted=counted,
                                      counted_by=counted_by, source="cycle_count"))
            case = None
            if product.is_controlled():
                case = self.ledger.open_case_if_needed(product.product_id, location,
                                                       expected, counted)
            results.append({"product_id": product.product_id, "location": location,
                            "expected": float(expected), "counted": float(counted),
                            "variance": float(counted - expected),
                            "case_opened": case is not None})
        db.session.commit()
        return results

    def report(self, on_date=None):
        """
        One row per product and location that has stock.
        counted/variance are filled in only if it was counted that day.
        """
        on_date = to_date(on_date) if on_date else today()
        start = datetime.combine(on_date, time.min)
        end = start + timedelta(days=1)

        pairs = db.session.query(Batch.product_id, Batch.location).distinct().all()

        rows = []
        for product_id, location in sorted(pairs):
            product = db.session.get(Product, product_id)
            expected = self.expected(product, location)

            last_count = (StockCount.query
                          .filter(StockCount.product_id == product_id,
                                  StockCount.location == location,
                                  StockCount.at >= start, StockCount.at < end)
                          .order_by(StockCount.at.desc())
                          .first())

            counted = Decimal(str(last_count.counted)) if last_count else None
            variance = (counted - expected) if counted is not None else None

            rows.append({
                "product_id": product_id,
                "location": location,
                "controlled": product.is_controlled(),
                "ledger": float(expected),
                "counted": float(counted) if counted is not None else None,
                "variance": float(variance) if variance is not None else None,
                "flag": bool(product.is_controlled() and variance not in (None, 0)),
            })
        return rows
