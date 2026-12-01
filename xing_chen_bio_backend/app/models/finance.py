"""Finance models strictly mapped 1:1 to `order_payment` and `refund`."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import RefundStatus
from app.models.base import (
    BaseModel,
    TenantMixin,
    TimestampMixin,
    UBigInt,
    UTinyInt,
)


class OrderPayment(BaseModel, TenantMixin, TimestampMixin):
    """订单支付流水表 (`order_payment`, 永久留存无 deleted_at)."""

    __tablename__ = "order_payment"
    __table_args__ = (
        UniqueConstraint("company_id", "pay_no", name="uk_pay_company_no"),
        Index("idx_pay_company_order", "company_id", "order_id"),
        Index("idx_pay_company_third", "company_id", "third_party_no"),
        Index("idx_pay_company_time", "company_id", "pay_time"),
    )

    pay_no: Mapped[str] = mapped_column(String(32), nullable=False)
    order_id: Mapped[int] = mapped_column(UBigInt, nullable=False)
    pay_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    pay_method: Mapped[str | None] = mapped_column(String(20), nullable=True, default="")
    pay_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[int | None] = mapped_column(UTinyInt, nullable=True, default=0)
    third_party_no: Mapped[str | None] = mapped_column(String(64), nullable=True, default="")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, default="")


class Refund(BaseModel, TenantMixin, TimestampMixin):
    """退款流水表 (`refund`, 永久留存无 deleted_at)."""

    __tablename__ = "refund"
    __table_args__ = (
        UniqueConstraint("company_id", "refund_no", name="uk_refund_company_no"),
        Index("idx_refund_company_order", "company_id", "order_id"),
        Index("idx_refund_company_return", "company_id", "return_id"),
        Index("idx_refund_company_time", "company_id", "refund_time"),
    )

    refund_no: Mapped[str] = mapped_column(String(32), nullable=False)
    order_id: Mapped[int] = mapped_column(UBigInt, nullable=False)
    return_id: Mapped[int | None] = mapped_column(UBigInt, nullable=True)
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    refund_method: Mapped[str | None] = mapped_column(String(20), nullable=True, default="")
    refund_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str | None] = mapped_column(
        String(20), nullable=True, default=RefundStatus.PROCESSING.value
    )
    third_party_no: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True, default="")
