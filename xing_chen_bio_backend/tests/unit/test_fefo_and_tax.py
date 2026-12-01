"""Unit tests for FEFO batch allocation algorithm and VAT tax calculation."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import StockShortageError
from app.services.finance_service import calculate_vat_breakdown
from app.services.inventory_service import plan_fefo_allocations


def test_fefo_selects_earliest_expire_date_first():
    batches = [
        {
            "id": 2,
            "batch_no": "B-LATE",
            "available_qty": Decimal("50"),
            "purchase_price": Decimal("100"),
            "expire_date": date(2027, 12, 31),
        },
        {
            "id": 1,
            "batch_no": "B-EARLY",
            "available_qty": Decimal("20"),
            "purchase_price": Decimal("90"),
            "expire_date": date(2027, 3, 1),
        },
        {
            "id": 3,
            "batch_no": "B-NO-EXPIRY",
            "available_qty": Decimal("100"),
            "purchase_price": Decimal("95"),
            "expire_date": None,
        },
    ]

    plan = plan_fefo_allocations(batches, Decimal("35"))
    assert len(plan) == 2
    assert plan[0].batch_no == "B-EARLY"
    assert plan[0].qty == Decimal("20")
    assert plan[1].batch_no == "B-LATE"
    assert plan[1].qty == Decimal("15")


def test_fefo_raises_on_shortage():
    batches = [
        {
            "id": 1,
            "batch_no": "B-1",
            "available_qty": Decimal("10"),
            "purchase_price": Decimal("80"),
            "expire_date": date(2027, 5, 1),
        }
    ]
    with pytest.raises(StockShortageError):
        plan_fefo_allocations(batches, Decimal("15"))


def test_vat_tax_breakdown():
    excl, tax = calculate_vat_breakdown(Decimal("1130.00"), Decimal("0.13"))
    assert excl == Decimal("1000.00")
    assert tax == Decimal("130.00")

    excl6, tax6 = calculate_vat_breakdown(Decimal("106.00"), Decimal("0.06"))
    assert excl6 == Decimal("100.00")
    assert tax6 == Decimal("6.00")
