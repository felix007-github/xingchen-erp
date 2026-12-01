"""Organization schemas aligned with company, shop, warehouse, employee, employee_shop_charge, sys_dict."""

from __future__ import annotations

from datetime import date

from pydantic import Field

from app.core.constants import PlatformType
from app.schemas.base import AppSchema


class CompanyUpdateSchema(AppSchema):
    company_name: str | None = Field(default=None, min_length=1, max_length=255)
    short_name: str | None = Field(default=None, max_length=100)
    contact_person: str | None = Field(default=None, max_length=50)
    contact_phone: str | None = Field(default=None, max_length=20)
    legal_person: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=255)
    tax_no: str | None = Field(default=None, max_length=50)


class ShopCreateSchema(AppSchema):
    shop_name: str = Field(..., min_length=1, max_length=100)
    platform: PlatformType = PlatformType.OFFLINE
    shop_url: str = ""


class ShopUpdateSchema(AppSchema):
    shop_name: str | None = Field(default=None, min_length=1, max_length=100)
    platform: PlatformType | None = None
    shop_url: str | None = None
    status: int | None = Field(default=None, ge=0, le=1)


class WarehouseCreateSchema(AppSchema):
    warehouse_code: str = Field(..., min_length=1, max_length=64)
    warehouse_name: str = Field(..., min_length=1, max_length=128)
    address: str = ""
    contact: str = ""
    phone: str = ""
    is_enable: int = Field(default=1, ge=0, le=1)
    remark: str = ""


class WarehouseUpdateSchema(AppSchema):
    warehouse_name: str | None = Field(default=None, min_length=1, max_length=128)
    address: str | None = None
    contact: str | None = None
    phone: str | None = None
    is_enable: int | None = Field(default=None, ge=0, le=1)
    remark: str | None = None


class EmployeeCreateSchema(AppSchema):
    name: str = Field(..., min_length=1, max_length=50)
    phone: str = ""
    status: int = Field(default=1, ge=0, le=1)


class EmployeeUpdateSchema(AppSchema):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    phone: str | None = None
    status: int | None = Field(default=None, ge=0, le=1)


class EmployeeShopChargeCreateSchema(AppSchema):
    employee_id: int
    shop_id: int
    start_date: date | None = None
    end_date: date | None = None
    is_valid: int = Field(default=1, ge=0, le=1)


class SysDictCreateSchema(AppSchema):
    dict_type: str = Field(..., min_length=1, max_length=50)
    dict_code: str = Field(..., min_length=1, max_length=50)
    dict_label: str = Field(..., min_length=1, max_length=100)
    dict_value: str = ""
    sort: int = 0
    remark: str = ""


class SysDictUpdateSchema(AppSchema):
    dict_label: str | None = Field(default=None, min_length=1, max_length=100)
    dict_value: str | None = None
    sort: int | None = None
    status: int | None = Field(default=None, ge=0, le=1)
    remark: str | None = None
