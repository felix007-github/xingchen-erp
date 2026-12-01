"""Date, payment term, and shelf-life expiry calculation utilities."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone


def utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def today_utc() -> date:
    """Return current UTC date."""
    return utcnow().date()


def calc_due_date(base_date: date, payment_terms_days: int = 0) -> date:
    """Compute receivable/payable due date given net payment days (e.g. Net 30 / Net 60)."""
    if payment_terms_days < 0:
        raise ValueError("payment_terms_days must be non-negative")
    return base_date + timedelta(days=payment_terms_days)


def days_until_expiry(expiry_date: date, ref_date: date | None = None) -> int:
    """Compute remaining days until a raw material batch expires (negative if expired)."""
    current = ref_date or today_utc()
    return (expiry_date - current).days


def is_near_expiry(
    expiry_date: date,
    *,
    warning_days: int = 90,
    ref_date: date | None = None,
) -> bool:
    """Return True if batch is not yet expired and expires within warning_days."""
    remaining = days_until_expiry(expiry_date, ref_date=ref_date)
    return 0 <= remaining <= warning_days
