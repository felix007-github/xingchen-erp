"""Unit tests for document codegen and date/expiry utilities."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from app.utils.codegen import generate_doc_no
from app.utils.date_util import calc_due_date, days_until_expiry, is_near_expiry


def test_generate_doc_no_with_seq():
    dt = datetime(2026, 12, 1, 8, 30, tzinfo=timezone.utc)
    assert generate_doc_no("ord", seq=7, dt=dt) == "ORD202612010007"
    assert generate_doc_no("PO", seq=123, dt=dt) == "PO202612010123"


def test_generate_doc_no_random_suffix():
    no = generate_doc_no("DN")
    assert no.startswith("DN")
    assert len(no) == 2 + 8 + 6


def test_due_date_and_expiry_helpers():
    base = date(2026, 12, 1)
    assert calc_due_date(base, 30) == date(2026, 12, 31)
    assert days_until_expiry(date(2026, 12, 20), ref_date=base) == 19
    assert is_near_expiry(date(2027, 1, 15), warning_days=90, ref_date=base) is True
    assert is_near_expiry(date(2027, 6, 1), warning_days=90, ref_date=base) is False
    assert is_near_expiry(date(2026, 11, 30), warning_days=90, ref_date=base) is False

    with pytest.raises(ValueError):
        calc_due_date(base, -5)
