
from datetime import date, datetime
from zoneinfo import ZoneInfo


NEAR_EXPIRY_DAYS = 30
EXPIRY_JOB_TIME = "00:15"
TIMEZONE = "Asia/Kolkata"
ACTIVE_BATCH_STATUSES = {"available", "near_expiry"}


class ExpiryManagementService:

    NEAR_EXPIRY_DAYS = 30
    EXPIRY_JOB_TIME = "00:15"
    TIMEZONE = "Asia/Kolkata"
    ACTIVE_BATCH_STATUSES = {"available", "near_expiry"}

    @staticmethod
    def to_date(value):
        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        return date.fromisoformat(value)

    def current_local_date(self, timezone_name=None):
        timezone_name = timezone_name or self.TIMEZONE
        return datetime.now(ZoneInfo(timezone_name)).date()

    def _build_warning(self, batch, days_remaining):
        expiry = self.to_date(batch["expiry_date"])

        return {
            "batch_id": batch["batch_id"],
            "product_id": batch["product_id"],
            "expiry_date": expiry.isoformat(),
            "days_remaining": days_remaining,
            "message": (
                f"Batch {batch['batch_id']} expires in "
                f"{days_remaining} day(s) on {expiry.isoformat()}"
            ),
        }

    def run_expiry_job(
        self,
        data,
        today=None,
        near_expiry_days=NEAR_EXPIRY_DAYS
    ):
        if near_expiry_days < 0:
            return {
                "status_code": 400,
                "result": "error",
                "error": "invalid near_expiry_days"
            }

        run_date = (
            self.to_date(today)
            if today is not None
            else self.current_local_date()
        )

        quarantined = []
        near_expiry = []
        warnings = []

        for batch in data.get("batches", []):

            if batch.get("status") not in self.ACTIVE_BATCH_STATUSES:
                continue

            expiry = self.to_date(batch["expiry_date"])
            days_remaining = (expiry - run_date).days

            if days_remaining <= 0:
                batch["status"] = "quarantined"
                quarantined.append(batch["batch_id"])

            elif days_remaining <= near_expiry_days:
                batch["status"] = "near_expiry"
                near_expiry.append(batch["batch_id"])
                warnings.append(
                    self._build_warning(batch, days_remaining)
                )

        summary = {
            "status_code": 200,
            "result": "completed",
            "run_date": run_date.isoformat(),
            "timezone": self.TIMEZONE,
            "scheduled_time": self.EXPIRY_JOB_TIME,
            "quarantined": quarantined,
            "near_expiry": near_expiry,
            "warnings": warnings,
        }

        data.setdefault("expiry_runs", []).append(summary)

        return summary

    def get_near_expiry_warnings(
        self,
        data,
        today=None,
        near_expiry_days=NEAR_EXPIRY_DAYS
    ):
        run_date = (
            self.to_date(today)
            if today is not None
            else self.current_local_date()
        )

        warnings = []

        for batch in data.get("batches", []):

            if batch.get("status") not in self.ACTIVE_BATCH_STATUSES:
                continue

            expiry = self.to_date(batch["expiry_date"])
            days_remaining = (expiry - run_date).days

            if 0 < days_remaining <= near_expiry_days:
                warnings.append(
                    self._build_warning(batch, days_remaining)
                )

        return warnings


def run_expiry_job(data, today=None, near_expiry_days=30):
    service = ExpiryManagementService()
    return service.run_expiry_job(data, today, near_expiry_days)


def get_near_expiry_warnings(data, today=None, near_expiry_days=30):
    service = ExpiryManagementService()
    return service.get_near_expiry_warnings(
        data, today, near_expiry_days
    )


def to_date(value):
    return ExpiryManagementService.to_date(value)


def current_local_date(timezone_name="Asia/Kolkata"):
    service = ExpiryManagementService()
    return service.current_local_date(timezone_name)
