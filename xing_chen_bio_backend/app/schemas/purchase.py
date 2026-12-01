"""Purchase schemas aligned with `purchase_order` and `purchase_order_item`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import Field

from app.schemas.base import AppSchema, PaginationQuery


class PurchaseOrderItemInput(AppSchema):
    sku_id: int
    quote_id: int | None = None
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    remark: str = ""


class PurchaseOrderCreateSchema(AppSchema):
    supplier_id: int
    warehouse_id: int = Field(default=0, ge=0)
    shipping_fee: Decimal = Field(default=Decimal("0.00"), ge=0)
    expect_arrive_date: date | None = None
    remark: str = ""
    items: list[PurchaseOrderItemInput] = Field(..., min_length=1)


class PurchaseOrderUpdateSchema(AppSchema):
    warehouse_id: int | None = Field(default=None, ge=0)
    shipping_fee: Decimal | None = Field(default=None, ge=0)
    expect_arrive_date: date | None = None
    remark: str | None = None


class PurchaseOrderQuerySchema(PaginationQuery):
    supplier_id: int | None = None
    warehouse_id: int | None = None
    status: int | None = None


class PurchaseReceiveItemInput(AppSchema):
    purchase_item_id: int
    inbound_qty: Decimal = Field(..., gt=0)
    batch_no: str = Field(..., min_length=1, max_length=64)
    production_date: date | None = None
    expire_date: date | None = None


class PurchaseReceiveSchema(AppSchema):
    items: list[PurchaseReceiveItemInput] = Field(..., min_length=1)
    remark: str = ""
