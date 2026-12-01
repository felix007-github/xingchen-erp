"""Executive BI, SKU velocity, and customer reconciliation statement report service."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import desc, func, select

from app.core.constants import (
    DELETED_AT_ZERO,
    OrderStatus,
    PaymentRecordStatus,
    RefundStatus,
    SampleStatus,
)
from app.core.exceptions import NotFoundError
from app.extensions import db
from app.models.finance import OrderPayment, Refund
from app.models.fulfillment import SampleOrder
from app.models.order import BrushOrderCost, OrderInfo, OrderItem, OrderItemBatch
from app.models.partner import Customer
from app.models.product import Product, ProductSku


class ReportService:
    """Dashboard KPIs, SKU velocity rankings, and B2B reconciliation statements."""

    def get_dashboard_summary(
        self,
        *,
        company_id: int,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, Any]:
        order_filters = [
            OrderInfo.company_id == company_id,
            OrderInfo.deleted_at == DELETED_AT_ZERO,
            OrderInfo.is_exclude_stat == 0,
            OrderInfo.order_status != OrderStatus.CANCELLED.value,
        ]
        if start_date:
            order_filters.append(OrderInfo.created_at >= datetime.combine(start_date, time.min))
        if end_date:
            order_filters.append(OrderInfo.created_at <= datetime.combine(end_date, time.max))

        order_ids_sq = select(OrderInfo.id).where(*order_filters).subquery()

        agg = db.session.execute(
            select(
                func.count(OrderInfo.id).label("order_count"),
                func.coalesce(func.sum(OrderInfo.pay_amount), Decimal("0.00")).label("gmv"),
                func.coalesce(func.sum(OrderInfo.shipping_cost), Decimal("0.00")).label(
                    "shipping_cost"
                ),
            ).where(*order_filters)
        ).mappings().one()

        refunded = db.session.scalar(
            select(func.coalesce(func.sum(Refund.refund_amount), Decimal("0.00"))).where(
                Refund.company_id == company_id,
                Refund.status == RefundStatus.SUCCESS.value,
                Refund.order_id.in_(select(order_ids_sq.c.id)),
            )
        ) or Decimal("0.00")

        cogs = db.session.scalar(
            select(
                func.coalesce(
                    func.sum(OrderItemBatch.quantity * OrderItemBatch.cost_price),
                    Decimal("0.00"),
                )
            )
            .join(OrderItem, OrderItem.id == OrderItemBatch.order_item_id)
            .where(
                OrderItemBatch.company_id == company_id,
                OrderItem.company_id == company_id,
                OrderItem.deleted_at == DELETED_AT_ZERO,
                OrderItem.order_id.in_(select(order_ids_sq.c.id)),
            )
        ) or Decimal("0.00")

        brush_cost = db.session.scalar(
            select(
                func.coalesce(
                    func.sum(BrushOrderCost.commission_amount + BrushOrderCost.shipping_cost),
                    Decimal("0.00"),
                )
            ).where(BrushOrderCost.company_id == company_id)
        ) or Decimal("0.00")

        gmv = Decimal(agg["gmv"])
        shipping_cost = Decimal(agg["shipping_cost"])
        refunded_dec = Decimal(refunded)
        cogs_dec = Decimal(cogs).quantize(Decimal("0.01"))
        brush_dec = Decimal(brush_cost)

        net_sales = gmv - refunded_dec
        gross_profit = net_sales - cogs_dec - shipping_cost
        net_profit_est = gross_profit - brush_dec
        gross_margin = (
            (gross_profit / net_sales).quantize(Decimal("0.0001"))
            if net_sales > 0
            else Decimal("0.0000")
        )

        cust_counts = db.session.execute(
            select(OrderInfo.customer_id, func.count(OrderInfo.id).label("cnt"))
            .where(*order_filters, OrderInfo.customer_id.is_not(None))
            .group_by(OrderInfo.customer_id)
        ).all()
        active_customers = len(cust_counts)
        repurchase_customers = sum(1 for _, cnt in cust_counts if cnt >= 2)
        repurchase_rate = (
            round(repurchase_customers / active_customers, 4) if active_customers else 0.0
        )

        sample_rows = db.session.execute(
            select(SampleOrder.id, SampleOrder.customer_id, SampleOrder.status).where(
                SampleOrder.company_id == company_id,
                SampleOrder.deleted_at == DELETED_AT_ZERO,
                SampleOrder.status != SampleStatus.CANCELLED.value,
            )
        ).all()
        total_samples = len(sample_rows)
        ordered_customer_ids = {cid for cid, _ in cust_counts}
        converted_samples = sum(1 for _, cid, _ in sample_rows if cid in ordered_customer_ids)
        sample_conversion_rate = (
            round(converted_samples / total_samples, 4) if total_samples else 0.0
        )

        return {
            "order_count": int(agg["order_count"]),
            "gmv": gmv,
            "refund_amount": refunded_dec,
            "net_sales": net_sales,
            "cogs": cogs_dec,
            "shipping_cost": shipping_cost,
            "gross_profit": gross_profit,
            "gross_margin": gross_margin,
            "brush_cost": brush_dec,
            "net_profit_est": net_profit_est,
            "active_customers": active_customers,
            "repurchase_customers": repurchase_customers,
            "repurchase_rate": repurchase_rate,
            "total_samples": total_samples,
            "converted_samples": converted_samples,
            "sample_conversion_rate": sample_conversion_rate,
        }

    def get_sku_velocity(
        self,
        *,
        company_id: int,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Rank SKUs by sales revenue, volume, and outbound batch cost."""
        cost_sq = (
            select(
                OrderItemBatch.order_item_id.label("order_item_id"),
                func.coalesce(
                    func.sum(OrderItemBatch.quantity * OrderItemBatch.cost_price),
                    Decimal("0.00"),
                ).label("item_cost"),
            )
            .where(OrderItemBatch.company_id == company_id)
            .group_by(OrderItemBatch.order_item_id)
            .subquery()
        )

        stmt = (
            select(
                OrderItem.sku_id,
                ProductSku.sku_code,
                ProductSku.package_size,
                Product.product_name,
                func.count(func.distinct(OrderInfo.id)).label("order_count"),
                func.coalesce(func.sum(OrderItem.quantity), Decimal("0.0000")).label("total_qty"),
                func.coalesce(func.sum(OrderItem.total_price), Decimal("0.00")).label(
                    "sales_amount"
                ),
                func.coalesce(func.sum(cost_sq.c.item_cost), Decimal("0.00")).label("cost_amount"),
            )
            .join(OrderInfo, OrderInfo.id == OrderItem.order_id)
            .join(ProductSku, ProductSku.id == OrderItem.sku_id)
            .join(Product, Product.id == ProductSku.product_id)
            .outerjoin(cost_sq, cost_sq.c.order_item_id == OrderItem.id)
            .where(
                OrderItem.company_id == company_id,
                OrderItem.deleted_at == DELETED_AT_ZERO,
                OrderInfo.company_id == company_id,
                OrderInfo.deleted_at == DELETED_AT_ZERO,
                OrderInfo.is_exclude_stat == 0,
                OrderInfo.order_status != OrderStatus.CANCELLED.value,
            )
            .group_by(
                OrderItem.sku_id,
                ProductSku.sku_code,
                ProductSku.package_size,
                Product.product_name,
            )
            .order_by(desc("sales_amount"))
            .limit(limit)
        )
        if start_date:
            stmt = stmt.where(OrderInfo.created_at >= datetime.combine(start_date, time.min))
        if end_date:
            stmt = stmt.where(OrderInfo.created_at <= datetime.combine(end_date, time.max))

        results = []
        for row in db.session.execute(stmt).mappings().all():
            item = dict(row)
            item["gross_profit"] = (
                Decimal(item["sales_amount"]) - Decimal(item["cost_amount"])
            ).quantize(Decimal("0.01"))
            results.append(item)
        return results

    def build_customer_statement_rows(
        self,
        *,
        company_id: int,
        customer_id: int,
    ) -> tuple[str, list[dict[str, Any]]]:
        customer = db.session.scalars(
            select(Customer).where(
                Customer.id == customer_id,
                Customer.company_id == company_id,
                Customer.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if customer is None:
            raise NotFoundError("客户不存在")

        orders = db.session.scalars(
            select(OrderInfo)
            .where(
                OrderInfo.company_id == company_id,
                OrderInfo.customer_id == customer_id,
                OrderInfo.deleted_at == DELETED_AT_ZERO,
                OrderInfo.is_exclude_stat == 0,
                OrderInfo.order_status != OrderStatus.CANCELLED.value,
            )
            .order_by(OrderInfo.created_at.asc())
        ).all()

        order_ids = [o.id for o in orders]
        paid_map = (
            {
                r[0]: Decimal(r[1] or Decimal("0.00"))
                for r in db.session.execute(
                    select(OrderPayment.order_id, func.sum(OrderPayment.pay_amount))
                    .where(
                        OrderPayment.company_id == company_id,
                        OrderPayment.order_id.in_(order_ids),
                        OrderPayment.status == PaymentRecordStatus.SUCCESS.value,
                    )
                    .group_by(OrderPayment.order_id)
                ).all()
            }
            if order_ids
            else {}
        )
        refund_map = (
            {
                r[0]: Decimal(r[1] or Decimal("0.00"))
                for r in db.session.execute(
                    select(Refund.order_id, func.sum(Refund.refund_amount))
                    .where(
                        Refund.company_id == company_id,
                        Refund.order_id.in_(order_ids),
                        Refund.status == RefundStatus.SUCCESS.value,
                    )
                    .group_by(Refund.order_id)
                ).all()
            }
            if order_ids
            else {}
        )

        records: list[dict[str, Any]] = []
        for o in orders:
            receivable = Decimal(o.pay_amount) - refund_map.get(o.id, Decimal("0.00"))
            paid = paid_map.get(o.id, Decimal("0.00"))
            records.append(
                {
                    "order_no": o.order_no,
                    "order_date": o.created_at.date().isoformat() if o.created_at else "",
                    "receivable_amount": float(receivable),
                    "paid_amount": float(paid),
                    "unpaid_amount": float(receivable - paid),
                    "remark": o.remark or "",
                }
            )
        return customer.customer_name, records
