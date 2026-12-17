"""Small time helpers so every part of the app uses India time the same way."""

from datetime import datetime, date
from config import TIMEZONE


def now():
    """Current India time, without the timezone label (MySQL DATETIME has no timezone)."""
    return datetime.now(TIMEZONE).replace(tzinfo=None)


def today():
    return now().date()


def to_datetime(value):
    """Accept a datetime or text like '2026-12-15T10:00:00'."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None) if value.tzinfo else value
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo:
        parsed = parsed.astimezone(TIMEZONE).replace(tzinfo=None)
    return parsed


def to_date(value):
    """Accept a date, a datetime or text like '2027-06-30'."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])
