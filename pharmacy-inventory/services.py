"""OOP Service Layer for Pharmacy Inventory (HC-CP-05)."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import select
from models import (
    Administration,
    Batch,
    ControlledLedger,
    DiscrepancyCase,
    MedicationOrder,
    Movement,
    Product,
    ProductBarcode,
)

TIMEZONE = ZoneInfo("Asia/Kolkata")
ADMIN_WINDOW = timedelta(minutes=60)
NEAR_EXPIRY_DAYS = 30
USABLE_STATUSES = {"available", "near_expiry"}


class BaseService:
    """Shared base class for SQLAlchemy-backed domain services."""

    def __init__(self, session):
        self.session = session

    @staticmethod
    def now_local():
        return datetime.now(TIMEZONE)

    @staticmethod
    def is_controlled(product):
        if product is None or product.controlled_schedule is None:
            return False
        return product.controlled_schedule.strip().lower() not in {"", "none"}

    def get_latest_ledger_balance(self, product_id, location):
        stmt = (
            select(ControlledLedger)
            .where(
                ControlledLedger.product_id == product_id,
                ControlledLedger.location == location,
            )
        )
        rows = self.session.scalars(stmt).all()
        if not rows:
            return Decimal("0")
        return Decimal(str(rows[-1].running_balance))


class InventoryService(BaseService):
    """F-02 / F-05: Stock receipts and batch quarantine."""

    def receive_stock(self, product_id, lot_number, expiry_date, quantity, location, actor_id="system"):
        product = self.session.get(Product, product_id)
        if product is None:
            return 404, {"error": "product not found"}

        expiry = date.fromisoformat(expiry_date) if isinstance(expiry_date, str) else expiry_date
        today = self.now_local().date()
        if expiry <= today:
            return 422, {"error": "expiry in the past"}

        qty = Decimal(str(quantity))
        if qty <= Decimal("0"):
            return 422, {"error": "quantity must be positive"}

        status = "near_expiry" if (expiry - today).days <= NEAR_EXPIRY_DAYS else "available"
        batch = Batch(
            product_id=product_id,
            lot_number=lot_number,
            expiry_date=expiry,
            quantity_on_hand=qty,
            location=location,
            status=status,
        )
        self.session.add(batch)
        self.session.flush()

        movement = Movement(
            batch_id=batch.batch_id,
            type="receive",
            quantity=qty,
            order_id=None,
            actor_id=actor_id,
            at=self.now_local(),
        )
        self.session.add(movement)
        self.session.flush()

        if self.is_controlled(product):
            new_balance = self.get_latest_ledger_balance(product_id, location) + qty
            self.session.add(
                ControlledLedger(
                    product_id=product_id,
                    location=location,
                    movement_id=movement.movement_id,
                    running_balance=new_balance,
                )
            )

        self.session.commit()
        return 201, {"batch_id": batch.batch_id}

    def quarantine_batch(self, batch_id, reason=""):
        batch = self.session.get(Batch, batch_id)
        if batch is None:
            return 404, {"error": "batch not found"}
        if batch.status == "empty":
            return 409, {"error": "cannot quarantine empty batch"}

        batch.status = "quarantined"
        self.session.commit()
        return 200, {"status": "quarantined"}


class DispenseService(BaseService):
    """F-03 / R-02: FEFO dispensing against active medication orders."""

    def dispense(self, order_id, quantity, actor_id="system"):
        order = self.session.get(MedicationOrder, order_id)
        if order is None or order.status != "active":
            return 409, {"error": "order not active"}

        requested = Decimal(str(quantity))
        if requested <= Decimal("0"):
            return 422, {"error": "quantity must be positive"}

        today = self.now_local().date()
        stmt = (
            select(Batch)
            .where(
                Batch.product_id == order.product_id,
                Batch.status.in_(USABLE_STATUSES),
                Batch.expiry_date > today,
                Batch.quantity_on_hand > 0,
            )
            .order_by(Batch.expiry_date.asc())
        )
        batches = self.session.scalars(stmt).all()
        total_available = sum((Decimal(str(b.quantity_on_hand)) for b in batches), Decimal("0"))
        if total_available < requested:
            return 409, {"error": "no available batch"}

        product = self.session.get(Product, order.product_id)
        controlled = self.is_controlled(product)
        remaining = requested
        first_batch_id = None
        first_movement_id = None
        now = self.now_local()

        for batch in batches:
            if remaining <= Decimal("0"):
                break
            on_hand = Decimal(str(batch.quantity_on_hand))
            take = min(on_hand, remaining)
            batch.quantity_on_hand = on_hand - take
            if batch.quantity_on_hand == Decimal("0"):
                batch.status = "empty"

            movement = Movement(
                batch_id=batch.batch_id,
                type="dispense",
                quantity=-take,
                order_id=order_id,
                actor_id=actor_id,
                at=now,
            )
            self.session.add(movement)
            self.session.flush()

            if first_batch_id is None:
                first_batch_id = batch.batch_id
                first_movement_id = movement.movement_id

            if controlled:
                new_balance = self.get_latest_ledger_balance(order.product_id, batch.location) - take
                self.session.add(
                    ControlledLedger(
                        product_id=order.product_id,
                        location=batch.location,
                        movement_id=movement.movement_id,
                        running_balance=new_balance,
                    )
                )

            remaining -= take

        self.session.commit()
        return 201, {"batch_id": first_batch_id, "movement_id": first_movement_id}


class BedsideService(BaseService):
    """F-04 / R-01: Five-point bedside verification without override."""

    def verify_and_administer(
        self,
        order_id,
        patient_wristband_id,
        scanned_barcode,
        dose=None,
        route=None,
        batch_id=None,
        at=None,
    ):
        now = at or self.now_local()
        block_reason = self._check(order_id, patient_wristband_id, scanned_barcode, dose, route, batch_id, now)
        result = "blocked" if block_reason else "administered"

        self.session.add(
            Administration(
                order_id=order_id,
                batch_id=batch_id,
                scanned_patient_id=patient_wristband_id,
                scanned_barcode=scanned_barcode,
                result=result,
                block_reason=block_reason,
                at=now,
            )
        )

        if block_reason:
            self.session.commit()
            return 409, {"result": "blocked", "block_reason": block_reason}

        order = self.session.get(MedicationOrder, order_id)
        order.status = "completed"
        self.session.commit()
        return 200, {"result": "administered"}

    def _check(self, order_id, patient_wristband_id, scanned_barcode, dose, route, batch_id, now):
        order = self.session.get(MedicationOrder, order_id)
        if order is None or order.status != "active":
            return "order not active"

        barcode_row = self.session.get(ProductBarcode, scanned_barcode)
        if barcode_row is None:
            return "unknown product"

        if patient_wristband_id != order.patient_id:
            return "patient mismatch"

        if barcode_row.product_id != order.product_id:
            return "product mismatch"

        if dose is not None and Decimal(str(dose)) != Decimal(str(order.dose)):
            return "dose mismatch"

        if route is not None and route.strip().lower() != order.route.strip().lower():
            return "route mismatch"

        scheduled = order.scheduled_time
        if scheduled.tzinfo is None and now.tzinfo is not None:
            now_cmp = now.replace(tzinfo=None)
        elif scheduled.tzinfo is not None and now.tzinfo is None:
            now_cmp = now.replace(tzinfo=scheduled.tzinfo)
        else:
            now_cmp = now
        if abs(now_cmp - scheduled) > ADMIN_WINDOW:
            return "outside window"

        if batch_id is not None:
            batch = self.session.get(Batch, batch_id)
            if batch is None or batch.product_id != barcode_row.product_id:
                return "batch not usable"
            if batch.status not in USABLE_STATUSES:
                return "batch not usable"
            if batch.expiry_date <= now.date():
                return "batch not usable"

        return None


class ControlledService(BaseService):
    """F-06 / R-04 / R-05: Two-staff controlled substance shift handover."""

    def shift_handover(self, location, counts, staff_1, staff_2):
        s1 = (staff_1 or "").strip()
        s2 = (staff_2 or "").strip()
        if not s1 or not s2 or s1 == s2:
            return 422, {"error": "same person for both staff"}

        now = self.now_local()
        discrepancies = []
        for item in counts:
            product_id = item["product_id"]
            counted = Decimal(str(item["counted"]))
            expected = self.get_latest_ledger_balance(product_id, location)
            variance = counted - expected
            if variance != Decimal("0"):
                case = DiscrepancyCase(
                    product_id=product_id,
                    location=location,
                    expected=expected,
                    counted=counted,
                    status="open",
                    opened_at=now,
                )
                self.session.add(case)
                self.session.flush()
                discrepancies.append({
                    "case_id": case.case_id,
                    "product_id": product_id,
                    "location": location,
                    "expected": float(expected),
                    "counted": float(counted),
                    "variance": float(variance),
                    "status": "open",
                })

        self.session.commit()
        return 200, {"discrepancies": discrepancies}


class ReconciliationService(BaseService):
    """F-07 / R-05: Daily reconciliation report."""

    def daily_reconciliation(self, target_date=None):
        cases = self.session.scalars(select(DiscrepancyCase)).all()
        if target_date:
            cases = [c for c in cases if c.opened_at.date().isoformat() == target_date]

        report = []
        for case in cases:
            ledger_val = float(case.expected)
            counted_val = float(case.counted)
            report.append({
                "product_id": case.product_id,
                "location": case.location,
                "ledger": ledger_val,
                "counted": counted_val,
                "variance": counted_val - ledger_val,
            })
        return 200, report
