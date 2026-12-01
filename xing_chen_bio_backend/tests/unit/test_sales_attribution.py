"""Unit tests for deterministic sales attribution rules (`employee_shop_charge`)."""

from __future__ import annotations

from app.services.order_service import resolve_sales_attribution


def test_sales_attribution_priority_chain():
    assert resolve_sales_attribution(
        explicit_employee_id=10,
        shop_charge_employee_id=20,
        operator_employee_id=30,
    ) == (10, "explicit")

    assert resolve_sales_attribution(
        explicit_employee_id=None,
        shop_charge_employee_id=20,
        operator_employee_id=30,
    ) == (20, "employee_shop_charge")

    assert resolve_sales_attribution(
        explicit_employee_id=None,
        shop_charge_employee_id=None,
        operator_employee_id=30,
    ) == (30, "operator_fallback")

    assert resolve_sales_attribution(
        explicit_employee_id=None,
        shop_charge_employee_id=None,
        operator_employee_id=None,
    ) == (None, "unassigned")
