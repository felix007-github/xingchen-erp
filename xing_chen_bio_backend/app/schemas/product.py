"""Product SPU / SKU schemas aligned with `product` and `product_sku`."""

from __future__ import annotations

from decimal import Decimal

from pydantic import Field

from app.schemas.base import AppSchema, PaginationQuery


class ProductCreateSchema(AppSchema):
    product_name: str = Field(..., min_length=1, max_length=255)
    product_alias: str = ""
    source: str = ""
    mesh_size: str = ""
    cas_no: str = ""
    category: str = ""
    subcategory: str = ""
    is_global: bool = False


class ProductUpdateSchema(AppSchema):
    product_name: str | None = Field(default=None, min_length=1, max_length=255)
    product_alias: str | None = None
    source: str | None = None
    mesh_size: str | None = None
    cas_no: str | None = None
    category: str | None = None
    subcategory: str | None = None
    status: int | None = Field(default=None, ge=0, le=1)


class ProductQuerySchema(PaginationQuery):
    category: str | None = None
    cas_no: str | None = None
    status: int | None = None


class ProductSkuCreateSchema(AppSchema):
    product_id: int
    package_size: str = Field(..., min_length=1, max_length=50)
    sku_code: str = Field(..., min_length=1, max_length=100)
    base_unit: str = Field(default="kg", max_length=20)
    aux_unit: str = ""
    unit_conversion: Decimal = Field(default=Decimal("1.0000"), gt=0)
    product_color: str = ""
    purity: Decimal | None = Field(default=None, ge=0, le=100)
    is_global: bool = False


class ProductSkuUpdateSchema(AppSchema):
    package_size: str | None = Field(default=None, min_length=1, max_length=50)
    base_unit: str | None = Field(default=None, max_length=20)
    aux_unit: str | None = None
    unit_conversion: Decimal | None = Field(default=None, gt=0)
    product_color: str | None = None
    purity: Decimal | None = Field(default=None, ge=0, le=100)
    status: int | None = Field(default=None, ge=0, le=1)


class ProductSkuQuerySchema(PaginationQuery):
    product_id: int | None = None
    status: int | None = None
