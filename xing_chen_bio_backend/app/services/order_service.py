"""Order & fulfillment service: full CRUD, sales attribution, SELF/DROP_SHIP, returns, samples."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select

from app.core.constants import (
    DELETED_AT_ZERO,
    DeliveryStatus,
    DeliveryType,
    DocPrefix,
    InventoryRefType,
    OrderStatus,
    OrderType,
    ReturnStatus,
    ReturnType,
    SampleStatus,
)
from app.core.context import RequestContext
from app.core.exceptions import BusinessError, NotFoundError
from app.extensions import db
from app.models.finance import OrderPayment, Refund
from app.models.fulfillment import (
    DeliveryItem,
    DeliveryNote,
    SalesReturnItem,
    SalesReturnNote,
    SampleItem,
    SampleOrder,
)
from app.models.order import BrushOrderCost, OrderInfo, OrderItem, OrderItemBatch
from app.models.org import EmployeeShopCharge
from app.models.partner import Customer, CustomerShopRel
from app.repositories.order_repo import OrderRepository
from app.schemas.order import (
    DeliveryCreateSchema,
    DeliveryQuerySchema,
    OrderCreateSchema,
    OrderQuerySchema,
    OrderUpdateSchema,
    SalesReturnCreateSchema,
    SalesReturnQuerySchema,
    SalesReturnStatusUpdateSchema,
    SampleOrderCreateSchema,
    SampleQuerySchema,
    SampleStatusUpdateSchema,
)
from app.services.auth_service import AuthService
from app.services.cost_service import resolve_sku_current_cost
from app.services.inventory_service import InventoryService
from app.utils.codegen import generate_doc_no
from app.utils.date_util import today_utc


def resolve_sales_attribution(
    *,
    explicit_employee_id: int | None,
    shop_charge_employee_id: int | None,
    operator_employee_id: int | None,
) -> tuple[int | None, str]:
    """Deterministic sales attribution priority aligned with `employee_shop_charge`."""
    if explicit_employee_id is not None:
        return explicit_employee_id, "explicit"
    if shop_charge_employee_id is not None:
        return shop_charge_employee_id, "employee_shop_charge"
    if operator_employee_id is not None:
        return operator_employee_id, "operator_fallback"
    return None, "unassigned"


class OrderService:
    """Sales orders, deliveries, returns, samples, and net sales performance."""

    def __init__(self) -> None:
        self.order_repo = OrderRepository()
        self.inventory_service = InventoryService()

    def _infer_sales_employee(
        self,
        *,
        company_id: int,
        shop_id: int,
        explicit_employee_id: int | None,
        operator_employee_id: int | None,
        ref_date: date | None = None,
    ) -> tuple[int | None, str]:
        check_date = ref_date or today_utc()
        charge = db.session.scalars(
            select(EmployeeShopCharge)
            .where(
                EmployeeShopCharge.company_id == company_id,
                EmployeeShopCharge.shop_id == shop_id,
                EmployeeShopCharge.is_valid == 1,
                EmployeeShopCharge.deleted_at == DELETED_AT_ZERO,
                EmployeeShopCharge.start_date <= check_date,
                (EmployeeShopCharge.end_date.is_(None))
                | (EmployeeShopCharge.end_date >= check_date),
            )
            .order_by(EmployeeShopCharge.start_date.desc(), EmployeeShopCharge.id.desc())
        ).first()
        return resolve_sales_attribution(
            explicit_employee_id=explicit_employee_id,
            shop_charge_employee_id=charge.employee_id if charge else None,
            operator_employee_id=operator_employee_id,
        )

    # --- Sales Orders ---

    def create_order(
        self,
        *,
        company_id: int,
        payload: OrderCreateSchema,
        operator_employee_id: int | None = None,
    ) -> dict[str, Any]:
        customer: Customer | None = None
        if payload.customer_id is not None:
            customer = db.session.scalars(
                select(Customer).where(
                    Customer.id == payload.customer_id,
                    Customer.company_id == company_id,
                    Customer.deleted_at == DELETED_AT_ZERO,
                )
            ).first()
            if customer is None:
                raise NotFoundError("客户不存在")

        employee_id, attribution_source = self._infer_sales_employee(
            company_id=company_id,
            shop_id=payload.shop_id,
            explicit_employee_id=payload.employee_id,
            operator_employee_id=operator_employee_id,
        )

        is_brush = payload.order_type == OrderType.BRUSH or payload.is_exclude_stat == 1
        order = OrderInfo(
            company_id=company_id,
            shop_id=payload.shop_id,
            platform_order_no=payload.platform_order_no,
            order_no=generate_doc_no(DocPrefix.ORDER.value),
            order_type=OrderType.BRUSH.value if is_brush else payload.order_type.value,
            customer_id=payload.customer_id,
            employee_id=employee_id,
            consignee=payload.consignee or (customer.contact_person if customer else ""),
            consignee_phone=payload.consignee_phone or (customer.phone if customer else ""),
            consignee_address=payload.consignee_address,
            order_status=OrderStatus.PENDING.value,
            pay_status=0,
            is_exclude_stat=1 if is_brush else 0,
            remark=payload.remark,
            shipping_cost=Decimal("0.00"),
        )
        db.session.add(order)
        db.session.flush()

        total = Decimal("0.00")
        items: list[OrderItem] = []
        for item_in in payload.items:
            # Always freeze authoritative live cost snapshot on order creation (never linked dynamically)
            snap = resolve_sku_current_cost(company_id=company_id, sku_id=item_in.sku_id)
            if snap.cost_source != "NONE":
                cost_snapshot = snap.cost_price
                cost_source = snap.cost_source
            elif item_in.manual_cost_price is not None:
                cost_snapshot = item_in.manual_cost_price.quantize(Decimal("0.0001"))
                cost_source = "MANUAL"
            else:
                cost_snapshot = Decimal("0.0000")
                cost_source = "NONE"

            if item_in.unit_price is not None:
                unit_price = item_in.unit_price
            else:
                unit_price = (cost_snapshot + (item_in.markup_amount or Decimal("0"))).quantize(
                    Decimal("0.0001")
                )
                if unit_price < 0:
                    raise BusinessError("加价后的成交单价不能为负数")

            total_price = (item_in.quantity * unit_price).quantize(Decimal("0.01"))
            total += total_price
            item = OrderItem(
                company_id=company_id,
                order_id=order.id,
                sku_id=item_in.sku_id,
                quantity=item_in.quantity,
                unit_price=unit_price,
                cost_price_snapshot=cost_snapshot,
                cost_source=cost_source,
                total_price=total_price,
            )
            db.session.add(item)
            items.append(item)

        order.pay_amount = total

        if customer is not None:
            if not is_brush:
                customer.order_count = int(customer.order_count or 0) + 1
            existing_rel = db.session.scalars(
                select(CustomerShopRel).where(
                    CustomerShopRel.company_id == company_id,
                    CustomerShopRel.customer_id == customer.id,
                    CustomerShopRel.shop_id == payload.shop_id,
                )
            ).first()
            if existing_rel is None:
                db.session.add(
                    CustomerShopRel(
                        company_id=company_id,
                        customer_id=customer.id,
                        shop_id=payload.shop_id,
                    )
                )

        db.session.commit()

        data = order.to_dict()
        data["attribution_source"] = attribution_source
        data["items"] = [i.to_dict() for i in items]
        return data

    def list_orders(
        self,
        *,
        company_id: int,
        query: OrderQuerySchema,
        ctx: RequestContext,
    ) -> tuple[list[dict[str, Any]], int]:
        stmt = self.order_repo.base_query(company_id=company_id)
        stmt = AuthService.apply_data_scope_filter(
            stmt,
            ctx=ctx,
            employee_col=OrderInfo.employee_id,
            shop_col=OrderInfo.shop_id,
        )
        if not query.include_brush:
            stmt = stmt.where(OrderInfo.is_exclude_stat == 0)
        if query.shop_id is not None:
            stmt = stmt.where(OrderInfo.shop_id == query.shop_id)
        if query.customer_id is not None:
            stmt = stmt.where(OrderInfo.customer_id == query.customer_id)
        if query.employee_id is not None:
            stmt = stmt.where(OrderInfo.employee_id == query.employee_id)
        if query.order_status:
            stmt = stmt.where(OrderInfo.order_status == query.order_status)
        if query.keyword:
            like = f"%{query.keyword}%"
            stmt = stmt.where(
                OrderInfo.order_no.ilike(like)
                | OrderInfo.platform_order_no.ilike(like)
                | OrderInfo.consignee.ilike(like)
            )
        if query.start_date:
            stmt = stmt.where(OrderInfo.created_at >= datetime.combine(query.start_date, time.min))
        if query.end_date:
            stmt = stmt.where(OrderInfo.created_at <= datetime.combine(query.end_date, time.max))
        stmt = stmt.order_by(OrderInfo.id.desc())
        rows, total = self.order_repo.paginate(stmt, page=query.page, page_size=query.page_size)
        return [r.to_dict() for r in rows], total

    def _get_order_checked(
        self,
        *,
        company_id: int,
        order_id: int,
        ctx: RequestContext | None = None,
        for_update: bool = False,
    ) -> OrderInfo:
        stmt = select(OrderInfo).where(
            OrderInfo.id == order_id,
            OrderInfo.company_id == company_id,
            OrderInfo.deleted_at == DELETED_AT_ZERO,
        )
        if for_update:
            stmt = stmt.with_for_update()
        order = db.session.scalars(stmt).first()
        if order is None:
            raise NotFoundError("销售订单不存在")
        if ctx is not None:
            AuthService.assert_record_in_scope(
                ctx=ctx,
                employee_id=order.employee_id,
                shop_id=order.shop_id,
            )
        return order

    def get_order_detail(
        self,
        *,
        company_id: int,
        order_id: int,
        ctx: RequestContext | None = None,
    ) -> dict[str, Any]:
        order = self._get_order_checked(company_id=company_id, order_id=order_id, ctx=ctx)
        items = db.session.scalars(
            select(OrderItem).where(
                OrderItem.company_id == company_id,
                OrderItem.order_id == order.id,
                OrderItem.deleted_at == DELETED_AT_ZERO,
            )
        ).all()
        item_ids = [i.id for i in items]
        batches = (
            db.session.scalars(
                select(OrderItemBatch).where(
                    OrderItemBatch.company_id == company_id,
                    OrderItemBatch.order_item_id.in_(item_ids),
                )
            ).all()
            if item_ids
            else []
        )
        deliveries = db.session.scalars(
            select(DeliveryNote).where(
                DeliveryNote.company_id == company_id,
                DeliveryNote.order_id == order.id,
                DeliveryNote.deleted_at == DELETED_AT_ZERO,
            )
        ).all()
        payments = db.session.scalars(
            select(OrderPayment).where(
                OrderPayment.company_id == company_id,
                OrderPayment.order_id == order.id,
            )
        ).all()
        refunds = db.session.scalars(
            select(Refund).where(
                Refund.company_id == company_id,
                Refund.order_id == order.id,
            )
        ).all()
        brush_cost = db.session.scalars(
            select(BrushOrderCost).where(
                BrushOrderCost.company_id == company_id,
                BrushOrderCost.order_id == order.id,
            )
        ).first()

        data = order.to_dict()
        enriched_items = []
        snapshot_cost_total = Decimal("0.00")
        for i in items:
            d = i.to_dict()
            unit_markup = (Decimal(i.unit_price) - Decimal(i.cost_price_snapshot)).quantize(
                Decimal("0.0001")
            )
            line_cost = (Decimal(i.quantity) * Decimal(i.cost_price_snapshot)).quantize(
                Decimal("0.01")
            )
            snapshot_cost_total += line_cost
            d["unit_markup"] = unit_markup
            d["snapshot_line_profit"] = (Decimal(i.total_price) - line_cost).quantize(
                Decimal("0.01")
            )
            enriched_items.append(d)
        data["items"] = enriched_items
        data["snapshot_cost_total"] = snapshot_cost_total
        data["snapshot_profit_est"] = (Decimal(order.pay_amount) - snapshot_cost_total).quantize(
            Decimal("0.01")
        )
        data["batch_allocations"] = [b.to_dict() for b in batches]
        data["deliveries"] = [d.to_dict() for d in deliveries]
        data["payments"] = [p.to_dict() for p in payments]
        data["refunds"] = [r.to_dict() for r in refunds]
        data["brush_cost"] = brush_cost.to_dict() if brush_cost else None
        return data

    def update_order(
        self,
        *,
        company_id: int,
        order_id: int,
        payload: OrderUpdateSchema,
        ctx: RequestContext | None = None,
    ) -> dict[str, Any]:
        order = self._get_order_checked(company_id=company_id, order_id=order_id, ctx=ctx)
        if order.order_status == OrderStatus.CANCELLED.value:
            raise BusinessError("已取消的订单不允许编辑")
        for k, v in payload.model_dump(exclude_none=True).items():
            setattr(order, k, v)
        db.session.commit()
        return order.to_dict()

    def assign_sales(
        self,
        *,
        company_id: int,
        order_id: int,
        employee_id: int,
    ) -> dict[str, Any]:
        order = self._get_order_checked(company_id=company_id, order_id=order_id)
        order.employee_id = employee_id
        db.session.commit()
        return order.to_dict()

    def finish_order(
        self,
        *,
        company_id: int,
        order_id: int,
        ctx: RequestContext | None = None,
    ) -> dict[str, Any]:
        order = self._get_order_checked(company_id=company_id, order_id=order_id, ctx=ctx)
        if order.order_status == OrderStatus.CANCELLED.value:
            raise BusinessError("已取消订单不能完结")
        order.order_status = OrderStatus.FINISHED.value
        order.finish_time = datetime.now().replace(microsecond=0)
        db.session.commit()
        return order.to_dict()

    def cancel_order(
        self,
        *,
        company_id: int,
        order_id: int,
        ctx: RequestContext | None = None,
    ) -> dict[str, Any]:
        order = self._get_order_checked(
            company_id=company_id, order_id=order_id, ctx=ctx, for_update=True
        )
        if order.order_status in {OrderStatus.DELIVERED.value, OrderStatus.FINISHED.value}:
            raise BusinessError("已发货或已完结的订单请走退货退款流程，不能直接取消")
        if order.order_status == OrderStatus.CANCELLED.value:
            return order.to_dict()

        order.order_status = OrderStatus.CANCELLED.value
        order.cancel_time = datetime.now().replace(microsecond=0)
        if order.customer_id is not None and order.is_exclude_stat == 0:
            customer = db.session.scalars(
                select(Customer).where(
                    Customer.id == order.customer_id,
                    Customer.company_id == company_id,
                    Customer.deleted_at == DELETED_AT_ZERO,
                )
            ).first()
            if customer is not None and (customer.order_count or 0) > 0:
                customer.order_count = int(customer.order_count) - 1
        db.session.commit()
        return order.to_dict()

    def delete_order(
        self,
        *,
        company_id: int,
        order_id: int,
        ctx: RequestContext | None = None,
    ) -> None:
        order = self._get_order_checked(
            company_id=company_id, order_id=order_id, ctx=ctx, for_update=True
        )
        if order.order_status not in {OrderStatus.PENDING.value, OrderStatus.CANCELLED.value}:
            raise BusinessError("仅待付款或已取消订单支持软删除")
        if (
            order.order_status != OrderStatus.CANCELLED.value
            and order.customer_id is not None
            and order.is_exclude_stat == 0
        ):
            customer = db.session.scalars(
                select(Customer).where(
                    Customer.id == order.customer_id,
                    Customer.company_id == company_id,
                    Customer.deleted_at == DELETED_AT_ZERO,
                )
            ).first()
            if customer is not None and (customer.order_count or 0) > 0:
                customer.order_count = int(customer.order_count) - 1

        order.soft_delete()
        order_items = db.session.scalars(
            select(OrderItem).where(
                OrderItem.company_id == company_id,
                OrderItem.order_id == order.id,
                OrderItem.deleted_at == DELETED_AT_ZERO,
            )
        ).all()
        for item in order_items:
            item.soft_delete()
        db.session.commit()

    # --- Deliveries (`delivery_note`, `delivery_item`, `order_item_batch`) ---

    def ship_order(
        self,
        *,
        company_id: int,
        payload: DeliveryCreateSchema,
        operator_id: int | None = None,
        ctx: RequestContext | None = None,
    ) -> dict[str, Any]:
        order = self._get_order_checked(
            company_id=company_id, order_id=payload.order_id, ctx=ctx, for_update=True
        )
        if order.order_status == OrderStatus.CANCELLED.value:
            raise BusinessError("已取消订单不能发货")

        order_items = list(
            db.session.scalars(
                select(OrderItem).where(
                    OrderItem.order_id == order.id,
                    OrderItem.company_id == company_id,
                    OrderItem.deleted_at == DELETED_AT_ZERO,
                )
            ).all()
        )
        if not order_items:
            raise BusinessError("订单无商品明细")
        item_map = {item.id: item for item in order_items}

        shipped_map = {
            row[0]: Decimal(row[1] or Decimal("0"))
            for row in db.session.execute(
                select(DeliveryItem.order_item_id, func.sum(DeliveryItem.quantity))
                .where(
                    DeliveryItem.company_id == company_id,
                    DeliveryItem.order_item_id.in_(list(item_map.keys())),
                )
                .group_by(DeliveryItem.order_item_id)
            ).all()
        }

        ship_plan: list[tuple[OrderItem, Decimal, Decimal]] = []
        if payload.items:
            for req_it in payload.items:
                o_item = item_map.get(req_it.order_item_id)
                if o_item is None:
                    raise NotFoundError(f"订单明细 {req_it.order_item_id} 不存在")
                remaining = Decimal(o_item.quantity) - shipped_map.get(o_item.id, Decimal("0"))
                if req_it.quantity > remaining:
                    raise BusinessError(f"订单明细 {o_item.id} 发货数量超过未发数量({remaining})")
                ship_plan.append((o_item, req_it.quantity, req_it.drop_ship_cost_price))
        else:
            for o_item in order_items:
                remaining = Decimal(o_item.quantity) - shipped_map.get(o_item.id, Decimal("0"))
                if remaining > 0:
                    ship_plan.append((o_item, remaining, Decimal("0.0000")))

        if not ship_plan:
            raise BusinessError("该订单已全部发货，无可发数量")

        now = datetime.now().replace(microsecond=0)
        is_drop_ship = payload.delivery_type == DeliveryType.DROP_SHIP
        effective_wh_id = 0 if is_drop_ship else payload.warehouse_id

        try:
            delivery = DeliveryNote(
                company_id=company_id,
                warehouse_id=effective_wh_id,
                shop_id=order.shop_id,
                delivery_no=generate_doc_no(DocPrefix.DELIVERY.value),
                order_id=order.id,
                logistics_company=payload.logistics_company,
                tracking_no=payload.tracking_no,
                shipping_cost=payload.shipping_cost,
                status=DeliveryStatus.SHIPPED.value,
                delivery_type=payload.delivery_type.value,
                supplier_id=payload.supplier_id if is_drop_ship else None,
                remark=payload.remark,
                ship_time=now,
            )
            db.session.add(delivery)
            db.session.flush()

            dn_items: list[DeliveryItem] = []
            batch_allocs: list[OrderItemBatch] = []
            total_cost = Decimal("0.00")

            for o_item, ship_qty, drop_cost in ship_plan:
                dn_item = DeliveryItem(
                    company_id=company_id,
                    warehouse_id=effective_wh_id,
                    shop_id=order.shop_id,
                    delivery_id=delivery.id,
                    order_item_id=o_item.id,
                    quantity=ship_qty,
                )
                db.session.add(dn_item)
                db.session.flush()
                dn_items.append(dn_item)

                if is_drop_ship:
                    alloc = OrderItemBatch(
                        company_id=company_id,
                        shop_id=order.shop_id,
                        warehouse_id=0,
                        order_item_id=o_item.id,
                        delivery_item_id=dn_item.id,
                        batch_id=None,
                        quantity=ship_qty,
                        cost_price=drop_cost,
                    )
                    db.session.add(alloc)
                    batch_allocs.append(alloc)
                    total_cost += (ship_qty * drop_cost).quantize(Decimal("0.01"))
                else:
                    slices = self.inventory_service.deduct_fefo(
                        company_id=company_id,
                        warehouse_id=effective_wh_id,
                        sku_id=o_item.sku_id,
                        qty=ship_qty,
                        ref_type=InventoryRefType.ORDER.value,
                        ref_id=order.id,
                        operator_id=operator_id,
                        remark=f"发货单 {delivery.delivery_no}",
                        commit=False,
                    )
                    for sl in slices:
                        alloc = OrderItemBatch(
                            company_id=company_id,
                            shop_id=order.shop_id,
                            warehouse_id=effective_wh_id,
                            order_item_id=o_item.id,
                            delivery_item_id=dn_item.id,
                            batch_id=sl.batch_id,
                            quantity=sl.qty,
                            cost_price=sl.cost_price,
                        )
                        db.session.add(alloc)
                        batch_allocs.append(alloc)
                        total_cost += (sl.qty * sl.cost_price).quantize(Decimal("0.01"))

            order.shipping_cost = Decimal(order.shipping_cost or Decimal("0.00")) + payload.shipping_cost
            order.delivery_time = now

            # Only transition order_status -> DELIVERED when ALL order items are fully shipped
            new_shipped_map = {
                row[0]: Decimal(row[1] or Decimal("0"))
                for row in db.session.execute(
                    select(DeliveryItem.order_item_id, func.sum(DeliveryItem.quantity))
                    .where(
                        DeliveryItem.company_id == company_id,
                        DeliveryItem.order_item_id.in_(list(item_map.keys())),
                    )
                    .group_by(DeliveryItem.order_item_id)
                ).all()
            }
            all_shipped = all(
                new_shipped_map.get(o_item.id, Decimal("0")) >= Decimal(o_item.quantity)
                for o_item in order_items
            )
            if all_shipped:
                order.order_status = OrderStatus.DELIVERED.value
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        data = delivery.to_dict()
        data["items"] = [i.to_dict() for i in dn_items]
        data["batch_allocations"] = [a.to_dict() for a in batch_allocs]
        data["shipment_cost_amount"] = total_cost
        return data

    def list_deliveries(
        self, *, company_id: int, query: DeliveryQuerySchema
    ) -> tuple[list[dict[str, Any]], int]:
        stmt = select(DeliveryNote).where(
            DeliveryNote.company_id == company_id,
            DeliveryNote.deleted_at == DELETED_AT_ZERO,
        )
        if query.order_id is not None:
            stmt = stmt.where(DeliveryNote.order_id == query.order_id)
        if query.shop_id is not None:
            stmt = stmt.where(DeliveryNote.shop_id == query.shop_id)
        if query.warehouse_id is not None:
            stmt = stmt.where(DeliveryNote.warehouse_id == query.warehouse_id)
        if query.delivery_type:
            stmt = stmt.where(DeliveryNote.delivery_type == query.delivery_type)
        if query.status:
            stmt = stmt.where(DeliveryNote.status == query.status)
        if query.keyword:
            like = f"%{query.keyword}%"
            stmt = stmt.where(
                DeliveryNote.delivery_no.ilike(like) | DeliveryNote.tracking_no.ilike(like)
            )
        total = int(db.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        offset = (query.page - 1) * query.page_size
        rows = db.session.scalars(
            stmt.order_by(DeliveryNote.id.desc()).offset(offset).limit(query.page_size)
        ).all()
        return [r.to_dict() for r in rows], total

    def get_delivery_detail(self, *, company_id: int, delivery_id: int) -> dict[str, Any]:
        dn = db.session.scalars(
            select(DeliveryNote).where(
                DeliveryNote.id == delivery_id,
                DeliveryNote.company_id == company_id,
                DeliveryNote.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if dn is None:
            raise NotFoundError("发货单不存在")
        items = db.session.scalars(
            select(DeliveryItem).where(
                DeliveryItem.company_id == company_id,
                DeliveryItem.delivery_id == dn.id,
            )
        ).all()
        item_ids = [i.id for i in items]
        allocs = (
            db.session.scalars(
                select(OrderItemBatch).where(
                    OrderItemBatch.company_id == company_id,
                    OrderItemBatch.delivery_item_id.in_(item_ids),
                )
            ).all()
            if item_ids
            else []
        )
        data = dn.to_dict()
        data["items"] = [i.to_dict() for i in items]
        data["batch_allocations"] = [a.to_dict() for a in allocs]
        return data

    def sign_delivery(self, *, company_id: int, delivery_id: int) -> dict[str, Any]:
        dn = db.session.scalars(
            select(DeliveryNote).where(
                DeliveryNote.id == delivery_id,
                DeliveryNote.company_id == company_id,
                DeliveryNote.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if dn is None:
            raise NotFoundError("发货单不存在")
        dn.status = DeliveryStatus.SIGNED.value
        dn.sign_time = datetime.now().replace(microsecond=0)
        db.session.commit()
        return dn.to_dict()

    # --- Sales Returns (`sales_return_note`, `sales_return_item`) ---

    def create_sales_return(
        self,
        *,
        company_id: int,
        payload: SalesReturnCreateSchema,
        operator_id: int | None = None,
        ctx: RequestContext | None = None,
    ) -> dict[str, Any]:
        order = self._get_order_checked(
            company_id=company_id, order_id=payload.order_id, ctx=ctx, for_update=True
        )
        if order.customer_id is None:
            raise BusinessError("原订单未绑定客户，无法创建退货单")

        order_items = {
            item.id: item
            for item in db.session.scalars(
                select(OrderItem).where(
                    OrderItem.order_id == order.id,
                    OrderItem.company_id == company_id,
                    OrderItem.deleted_at == DELETED_AT_ZERO,
                )
            ).all()
        }
        item_ids = list(order_items.keys())

        # Cumulative historical returned quantities (excluding REJECTED return notes)
        returned_map = (
            {
                row[0]: Decimal(row[1] or Decimal("0"))
                for row in db.session.execute(
                    select(SalesReturnItem.order_item_id, func.sum(SalesReturnItem.return_qty))
                    .join(SalesReturnNote, SalesReturnNote.id == SalesReturnItem.return_id)
                    .where(
                        SalesReturnItem.company_id == company_id,
                        SalesReturnItem.order_item_id.in_(item_ids),
                        SalesReturnNote.company_id == company_id,
                        SalesReturnNote.deleted_at == DELETED_AT_ZERO,
                        SalesReturnNote.status != ReturnStatus.REJECTED.value,
                    )
                    .group_by(SalesReturnItem.order_item_id)
                ).all()
            }
            if item_ids
            else {}
        )
        shipped_map = (
            {
                row[0]: Decimal(row[1] or Decimal("0"))
                for row in db.session.execute(
                    select(DeliveryItem.order_item_id, func.sum(DeliveryItem.quantity))
                    .where(
                        DeliveryItem.company_id == company_id,
                        DeliveryItem.order_item_id.in_(item_ids),
                    )
                    .group_by(DeliveryItem.order_item_id)
                ).all()
            }
            if item_ids
            else {}
        )

        try:
            sr_note = SalesReturnNote(
                company_id=company_id,
                warehouse_id=payload.warehouse_id,
                shop_id=order.shop_id,
                return_no=generate_doc_no(DocPrefix.RETURN.value),
                order_id=order.id,
                customer_id=order.customer_id,
                status=ReturnStatus.STORED.value,
                logistics_company=payload.logistics_company,
                tracking_no=payload.tracking_no,
                return_reason=payload.return_reason,
                remark=payload.remark,
            )
            db.session.add(sr_note)
            db.session.flush()

            sr_items: list[SalesReturnItem] = []
            for r_in in payload.items:
                o_item = order_items.get(r_in.order_item_id)
                if o_item is None:
                    raise NotFoundError(f"原订单明细 {r_in.order_item_id} 不存在")
                already_returned = returned_map.get(o_item.id, Decimal("0"))
                if already_returned + r_in.return_qty > Decimal(o_item.quantity):
                    raise BusinessError(
                        f"累计退货数量超出原订单数量（已退 {already_returned}，上限 {o_item.quantity}）"
                    )
                if r_in.return_type == ReturnType.RETURN_AND_REFUND:
                    shipped_qty = shipped_map.get(o_item.id, Decimal("0"))
                    if already_returned + r_in.return_qty > shipped_qty:
                        raise BusinessError(
                            f"退货回库数量超出已发货数量（已发 {shipped_qty}，已退 {already_returned}）"
                        )
                returned_map[o_item.id] = already_returned + r_in.return_qty

                batch_id = r_in.batch_id
                if r_in.return_type == ReturnType.RETURN_AND_REFUND and batch_id is None:
                    alloc = db.session.scalars(
                        select(OrderItemBatch).where(
                            OrderItemBatch.company_id == company_id,
                            OrderItemBatch.order_item_id == o_item.id,
                            OrderItemBatch.batch_id.is_not(None),
                        )
                    ).first()
                    batch_id = alloc.batch_id if alloc else None

                actual_qty = Decimal("0.0000")
                if r_in.return_type == ReturnType.RETURN_AND_REFUND and batch_id is not None:
                    self.inventory_service.restock_from_return(
                        company_id=company_id,
                        batch_id=batch_id,
                        qty=r_in.return_qty,
                        quality_status=r_in.quality_status,
                        return_id=sr_note.id,
                        operator_id=operator_id,
                        commit=False,
                    )
                    actual_qty = r_in.return_qty

                sri = SalesReturnItem(
                    company_id=company_id,
                    warehouse_id=payload.warehouse_id,
                    return_id=sr_note.id,
                    order_item_id=o_item.id,
                    batch_id=batch_id,
                    return_qty=r_in.return_qty,
                    actual_qty=actual_qty,
                    return_type=int(r_in.return_type),
                    quality_status=int(r_in.quality_status),
                )
                db.session.add(sri)
                sr_items.append(sri)

            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        data = sr_note.to_dict()
        data["items"] = [i.to_dict() for i in sr_items]
        return data

    def list_returns(
        self, *, company_id: int, query: SalesReturnQuerySchema
    ) -> tuple[list[dict[str, Any]], int]:
        stmt = select(SalesReturnNote).where(
            SalesReturnNote.company_id == company_id,
            SalesReturnNote.deleted_at == DELETED_AT_ZERO,
        )
        if query.order_id is not None:
            stmt = stmt.where(SalesReturnNote.order_id == query.order_id)
        if query.customer_id is not None:
            stmt = stmt.where(SalesReturnNote.customer_id == query.customer_id)
        if query.status:
            stmt = stmt.where(SalesReturnNote.status == query.status)
        if query.keyword:
            like = f"%{query.keyword}%"
            stmt = stmt.where(
                SalesReturnNote.return_no.ilike(like) | SalesReturnNote.tracking_no.ilike(like)
            )
        total = int(db.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        offset = (query.page - 1) * query.page_size
        rows = db.session.scalars(
            stmt.order_by(SalesReturnNote.id.desc()).offset(offset).limit(query.page_size)
        ).all()
        return [r.to_dict() for r in rows], total

    def get_return_detail(self, *, company_id: int, return_id: int) -> dict[str, Any]:
        note = db.session.scalars(
            select(SalesReturnNote).where(
                SalesReturnNote.id == return_id,
                SalesReturnNote.company_id == company_id,
                SalesReturnNote.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if note is None:
            raise NotFoundError("退货单不存在")
        items = db.session.scalars(
            select(SalesReturnItem).where(
                SalesReturnItem.company_id == company_id,
                SalesReturnItem.return_id == note.id,
            )
        ).all()
        data = note.to_dict()
        data["items"] = [i.to_dict() for i in items]
        return data

    def update_return_status(
        self,
        *,
        company_id: int,
        return_id: int,
        payload: SalesReturnStatusUpdateSchema,
    ) -> dict[str, Any]:
        note = db.session.scalars(
            select(SalesReturnNote).where(
                SalesReturnNote.id == return_id,
                SalesReturnNote.company_id == company_id,
                SalesReturnNote.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if note is None:
            raise NotFoundError("退货单不存在")
        note.status = payload.status.value
        if payload.remark is not None:
            note.remark = payload.remark
        db.session.commit()
        return note.to_dict()

    # --- Sample Orders (`sample_order`, `sample_item`) ---

    def create_sample_order(
        self,
        *,
        company_id: int,
        payload: SampleOrderCreateSchema,
        operator_employee_id: int | None = None,
    ) -> dict[str, Any]:
        sample = SampleOrder(
            company_id=company_id,
            warehouse_id=payload.warehouse_id,
            shop_id=payload.shop_id,
            sample_no=generate_doc_no(DocPrefix.SAMPLE.value),
            customer_id=payload.customer_id,
            employee_id=payload.employee_id or operator_employee_id,
            consignee=payload.consignee,
            consignee_phone=payload.consignee_phone,
            consignee_address=payload.consignee_address,
            status=SampleStatus.SHIPPED.value if payload.tracking_no else SampleStatus.INIT.value,
            sample_fee=payload.sample_fee,
            shipping_fee=payload.shipping_fee,
            logistics_company=payload.logistics_company,
            tracking_no=payload.tracking_no,
            remark=payload.remark,
        )
        db.session.add(sample)
        db.session.flush()

        items: list[SampleItem] = []
        for it in payload.items:
            s_item = SampleItem(
                company_id=company_id,
                shop_id=payload.shop_id,
                sample_order_id=sample.id,
                sku_id=it.sku_id,
                batch_id=it.batch_id,
                quantity=it.quantity,
            )
            db.session.add(s_item)
            items.append(s_item)

        db.session.commit()
        data = sample.to_dict()
        data["items"] = [i.to_dict() for i in items]
        return data

    def list_samples(
        self, *, company_id: int, query: SampleQuerySchema
    ) -> tuple[list[dict[str, Any]], int]:
        stmt = select(SampleOrder).where(
            SampleOrder.company_id == company_id,
            SampleOrder.deleted_at == DELETED_AT_ZERO,
        )
        if query.customer_id is not None:
            stmt = stmt.where(SampleOrder.customer_id == query.customer_id)
        if query.shop_id is not None:
            stmt = stmt.where(SampleOrder.shop_id == query.shop_id)
        if query.employee_id is not None:
            stmt = stmt.where(SampleOrder.employee_id == query.employee_id)
        if query.status:
            stmt = stmt.where(SampleOrder.status == query.status)
        if query.keyword:
            like = f"%{query.keyword}%"
            stmt = stmt.where(
                SampleOrder.sample_no.ilike(like) | SampleOrder.tracking_no.ilike(like)
            )
        total = int(db.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        offset = (query.page - 1) * query.page_size
        rows = db.session.scalars(
            stmt.order_by(SampleOrder.id.desc()).offset(offset).limit(query.page_size)
        ).all()
        return [r.to_dict() for r in rows], total

    def get_sample_detail(self, *, company_id: int, sample_id: int) -> dict[str, Any]:
        sample = db.session.scalars(
            select(SampleOrder).where(
                SampleOrder.id == sample_id,
                SampleOrder.company_id == company_id,
                SampleOrder.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if sample is None:
            raise NotFoundError("打样单不存在")
        items = db.session.scalars(
            select(SampleItem).where(
                SampleItem.company_id == company_id,
                SampleItem.sample_order_id == sample.id,
            )
        ).all()
        data = sample.to_dict()
        data["items"] = [i.to_dict() for i in items]
        return data

    def update_sample_status(
        self,
        *,
        company_id: int,
        sample_id: int,
        payload: SampleStatusUpdateSchema,
    ) -> dict[str, Any]:
        sample = db.session.scalars(
            select(SampleOrder).where(
                SampleOrder.id == sample_id,
                SampleOrder.company_id == company_id,
                SampleOrder.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if sample is None:
            raise NotFoundError("打样单不存在")
        sample.status = payload.status.value
        if payload.logistics_company is not None:
            sample.logistics_company = payload.logistics_company
        if payload.tracking_no is not None:
            sample.tracking_no = payload.tracking_no
        if payload.remark is not None:
            sample.remark = payload.remark
        db.session.commit()
        return sample.to_dict()

    def get_sales_performance(
        self,
        *,
        company_id: int,
        start_date: date | None = None,
        end_date: date | None = None,
        shop_id: int | None = None,
    ) -> list[dict[str, Any]]:
        return self.order_repo.sales_net_performance(
            company_id=company_id,
            start_date=start_date,
            end_date=end_date,
            shop_id=shop_id,
        )
