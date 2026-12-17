"""
F-05: Expiry job (HC-CP-05)

Scheduled daily at 00:15 local time (Asia/Kolkata) to quarantine batches with
expiry_date on or before today (R-03) and flag batches within 30 days
(NEAR_EXPIRY_DAYS = 30) as near_expiry with a warning (R-07).
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo
from dataclasses import dataclass

NEAR_EXPIRY_DAYS = 30
EXPIRY_JOB_TIME = "00:15"
TIMEZONE = "Asia/Kolkata"
ACTIVE_BATCH_STATUSES = {"available", "near_expiry"}

@dataclass
class ExpiryBatch:
    batch_id: str
    product_id: str
    expiry_date: date

    @classmethod
    def from_dict(cls, batch):
        return cls(
            batch_id=batch["batch_id"],
            product_id=batch["product_id"],
            expiry_date=to_date(batch["expiry_date"])
        )

    def days_remaining(self, today):
        return (self.expiry_date - today).days

    def is_expired(self, today):
        return self.days_remaining(today) <= 0

    def is_near_expiry(self, today, near_expiry_days):
        days = self.days_remaining(today)
        return 0 < days <= near_expiry_days


def to_date(value):
    """Accept a date, datetime, or ISO date string."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def current_local_date(timezone_name=TIMEZONE):
    """Return today's date in the configured local timezone."""
    return datetime.now(ZoneInfo(timezone_name)).date()


def _build_warning(batch, days_remaining):
    return {
        "batch_id": batch["batch_id"],
        "product_id": batch["product_id"],
        "expiry_date": to_date(batch["expiry_date"]).isoformat(),
        "days_remaining": days_remaining,
        "message": (
            f"Batch {batch['batch_id']} expires in {days_remaining} day(s) "
            f"on {to_date(batch['expiry_date']).isoformat()}"
        ),
    }


def run_expiry_job(data, today=None, near_expiry_days=NEAR_EXPIRY_DAYS):
    """
    Evaluate all active batches against today's date:
      - expiry_date <= today -> status = "quarantined" (R-03)
      - 0 < days_remaining <= near_expiry_days -> status = "near_expiry" + warning (R-07)

    Batches already "quarantined" or "empty" are left unchanged.
    """
    if near_expiry_days < 0:
        return {"status_code": 400, "result": "error", "error": "invalid near_expiry_days"}

    run_date = to_date(today) if today is not None else current_local_date()
    quarantined = []
    near_expiry = []
    warnings = []

    for batch in data.get("batches", []):
        if batch.get("status") not in ACTIVE_BATCH_STATUSES:
            continue

        expiry_batch = ExpiryBatch.from_dict(batch)
        days_remaining = expiry_batch.days_remaining(run_date)

        if expiry_batch.is_expired(run_date):
            batch["status"] = "quarantined"
            quarantined.append(batch["batch_id"])
        elif expiry_batch.is_near_expiry(run_date, near_expiry_days):
            batch["status"] = "near_expiry"
            near_expiry.append(batch["batch_id"])
            warnings.append(_build_warning(batch, days_remaining))

    summary = {
        "status_code": 200,
        "result": "completed",
        "run_date": run_date.isoformat(),
        "timezone": TIMEZONE,
        "scheduled_time": EXPIRY_JOB_TIME,
        "quarantined": quarantined,
        "near_expiry": near_expiry,
        "warnings": warnings,
    }
    data.setdefault("expiry_runs", []).append(summary)
    return summary


def get_near_expiry_warnings(data, today=None, near_expiry_days=NEAR_EXPIRY_DAYS):
    """Return warnings for usable batches expiring within near_expiry_days without mutating data."""
    run_date = to_date(today) if today is not None else current_local_date()
    warnings = []
    for batch in data.get("batches", []):
        if batch.get("status") not in ACTIVE_BATCH_STATUSES:
            continue
        expiry = to_date(batch["expiry_date"])
        days_remaining = (expiry - run_date).days
        if 0 < days_remaining <= near_expiry_days:
            warnings.append(_build_warning(batch, days_remaining))
    return warnings


def run_database_expiry_job(today=None, near_expiry_days=NEAR_EXPIRY_DAYS):
    """Run the existing expiry rules against batches stored in MySQL."""
    from extensions import db
    from models import Batch

    try:
        active_batches = Batch.query.filter(
            Batch.status.in_(ACTIVE_BATCH_STATUSES)
        ).all()

        data = {
            "batches": [
                {
                    "batch_id": batch.batch_id,
                    "product_id": batch.product_id,
                    "expiry_date": batch.expiry_date,
                    "status": batch.status,
                }
                for batch in active_batches
            ]
        }

        result = run_expiry_job(
            data,
            today=today,
            near_expiry_days=near_expiry_days,
        )

        if result["status_code"] != 200:
            return result

        updated_statuses = {
            batch["batch_id"]: batch["status"]
            for batch in data["batches"]
        }

        for batch in active_batches:
            batch.status = updated_statuses[batch.batch_id]

        db.session.commit()
        return result

    except Exception:
        db.session.rollback()
        raise

