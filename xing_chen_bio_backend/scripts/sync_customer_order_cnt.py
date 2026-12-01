"""Flask CLI command: reconcile cached `customer.order_count` against `order_info`."""

from __future__ import annotations

import click
from flask import Flask
from sqlalchemy import func, select

from app.core.constants import DELETED_AT_ZERO, OrderStatus
from app.extensions import db
from app.models.order import OrderInfo
from app.models.partner import Customer


def sync_customer_order_counts(company_id: int | None = None) -> int:
    """Recalculate `customer.order_count` from non-cancelled, non-brush `order_info` rows."""
    cust_stmt = select(Customer).where(Customer.deleted_at == DELETED_AT_ZERO)
    if company_id is not None:
        cust_stmt = cust_stmt.where(Customer.company_id == company_id)
    customers = list(db.session.scalars(cust_stmt).all())

    updated = 0
    for cust in customers:
        actual = int(
            db.session.scalar(
                select(func.count(OrderInfo.id)).where(
                    OrderInfo.company_id == cust.company_id,
                    OrderInfo.customer_id == cust.id,
                    OrderInfo.deleted_at == DELETED_AT_ZERO,
                    OrderInfo.is_exclude_stat == 0,
                    OrderInfo.order_status != OrderStatus.CANCELLED.value,
                )
            )
            or 0
        )
        if cust.order_count != actual:
            cust.order_count = actual
            updated += 1
    db.session.commit()
    return updated


def register_sync_customer_cli(app: Flask) -> None:
    @app.cli.command("sync-customer-order-cnt")
    @click.option("--company-id", type=int, default=None, help="Optional tenant company ID")
    def sync_customer_order_cnt_command(company_id: int | None) -> None:
        """Calibrate cached customer.order_count values."""
        updated = sync_customer_order_counts(company_id=company_id)
        click.echo(f"Calibrated customer.order_count for {updated} customer(s).")
