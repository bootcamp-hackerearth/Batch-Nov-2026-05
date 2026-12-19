
from datetime import date, datetime
from zoneinfo import ZoneInfo

from extensions import db
from models import Batch


NEAR_EXPIRY_DAYS = 30
EXPIRY_JOB_TIME = "00:15"
TIMEZONE = "Asia/Kolkata"
ACTIVE_BATCH_STATUSES = {"available", "near_expiry"}


def current_local_date():
    return datetime.now(ZoneInfo(TIMEZONE)).date()


def to_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def run_database_expiry_job(today=None, near_expiry_days=NEAR_EXPIRY_DAYS):
    if near_expiry_days < 0:
        return {
            "status_code": 400,
            "result": "error",
            "error": "invalid near_expiry_days"
        }

    run_date = to_date(today) if today is not None else current_local_date()

    quarantined = []
    near_expiry = []
    warnings = []

    try:
        batches = Batch.query.filter(
            Batch.status.in_(ACTIVE_BATCH_STATUSES)
        ).all()

        for batch in batches:
            days_remaining = (batch.expiry_date - run_date).days

            if days_remaining <= 0:
                batch.status = "quarantined"
                quarantined.append(batch.batch_id)

            elif days_remaining <= near_expiry_days:
                batch.status = "near_expiry"
                near_expiry.append(batch.batch_id)

                warnings.append({
                    "batch_id": batch.batch_id,
                    "product_id": batch.product_id,
                    "expiry_date": batch.expiry_date.isoformat(),
                    "days_remaining": days_remaining,
                    "message": (
                        f"Batch {batch.batch_id} expires in "
                        f"{days_remaining} day(s) on "
                        f"{batch.expiry_date.isoformat()}"
                    )
                })

        db.session.commit()

        return {
            "status_code": 200,
            "result": "completed",
            "run_date": run_date.isoformat(),
            "timezone": TIMEZONE,
            "scheduled_time": EXPIRY_JOB_TIME,
            "quarantined": quarantined,
            "near_expiry": near_expiry,
            "warnings": warnings
        }

    except Exception:
        db.session.rollback()
        raise


def get_near_expiry_warnings(today=None, near_expiry_days=NEAR_EXPIRY_DAYS):
    run_date = to_date(today) if today is not None else current_local_date()

    warnings = []

    batches = Batch.query.filter(
        Batch.status.in_(ACTIVE_BATCH_STATUSES)
    ).all()

    for batch in batches:
        days_remaining = (batch.expiry_date - run_date).days

        if 0 < days_remaining <= near_expiry_days:
            warnings.append({
                "batch_id": batch.batch_id,
                "product_id": batch.product_id,
                "expiry_date": batch.expiry_date.isoformat(),
                "days_remaining": days_remaining,
                "message": (
                    f"Batch {batch.batch_id} expires in "
                    f"{days_remaining} day(s) on "
                    f"{batch.expiry_date.isoformat()}"
                )
            })

    return warnings
