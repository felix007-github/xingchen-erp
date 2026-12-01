"""Shared Pydantic v2 base schemas and pagination models."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import DEFAULT_PAGE, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE

T = TypeVar("T")


class AppSchema(BaseModel):
    """Base schema with ORM compatibility and whitespace stripping."""

    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


class PaginationQuery(AppSchema):
    """Standard pagination query parameters."""

    page: int = Field(default=DEFAULT_PAGE, ge=1)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    keyword: str | None = None


class PageResult(AppSchema, Generic[T]):
    """Generic paginated response payload."""

    items: list[T]
    total: int
    page: int
    page_size: int
