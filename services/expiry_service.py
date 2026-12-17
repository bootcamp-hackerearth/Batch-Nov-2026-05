"""
F-05: Expiry job.

Runs daily at 00:15 India time (see `flask run-expiry` in app.py, which a
cron job or Task Scheduler can call). It:
  - quarantines batches whose expiry_date is today or earlier
  - flags batches expiring within 30 days as near_expiry (still dispensable, R-07)
"""

from datetime import timedelta

from clock import to_date, today
from config import NEAR_EXPIRY_DAYS
from database import db
from models import Batch


class ExpiryService:

    def run(self, on_date=None):
        on_date = to_date(on_date) if on_date else today()
        near_limit = on_date + timedelta(days=NEAR_EXPIRY_DAYS)

        quarantined, near_expiry = [], []

        for batch in Batch.query.all():
            if batch.status in ("quarantined", "empty"):
                continue

            if batch.expiry_date <= on_date:
                batch.status = "quarantined"
                quarantined.append(batch.batch_id)
            elif batch.expiry_date <= near_limit and batch.status != "near_expiry":
                batch.status = "near_expiry"
                near_expiry.append(batch.batch_id)

        db.session.commit()
        return {"date": on_date.isoformat(),
                "quarantined": quarantined,
                "near_expiry": near_expiry}

    def near_expiry_warnings(self):
        """Batches shown as a warning to the pharmacist (R-07)."""
        return Batch.query.filter_by(status="near_expiry").order_by(Batch.expiry_date).all()
