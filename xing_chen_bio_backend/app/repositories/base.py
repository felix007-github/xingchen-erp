"""Tenant-safe and sentinel-soft-delete-safe base repository class."""

from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy import Select, func, select

from app.core.constants import DELETED_AT_ZERO, GLOBAL_COMPANY_ID
from app.core.context import get_company_id
from app.core.exceptions import AuthError
from app.extensions import db
from app.models.base import BaseModel

ModelT = TypeVar("ModelT", bound=BaseModel)


class BaseRepository(Generic[ModelT]):
    """Generic repository enforcing company_id isolation and `deleted_at == 1970-01-01` filtering."""

    model: type[ModelT]

    def __init__(self, model: type[ModelT]) -> None:
        self.model = model

    def _resolve_company_id(self, company_id: int | None = None) -> int:
        cid = company_id if company_id is not None else get_company_id()
        if cid is None:
            raise AuthError("缺少租户上下文 company_id")
        return cid

    def base_query(
        self,
        *,
        company_id: int | None = None,
        include_global: bool = False,
        include_deleted: bool = False,
    ) -> Select[tuple[ModelT]]:
        stmt = select(self.model)
        if hasattr(self.model, "company_id"):
            cid = self._resolve_company_id(company_id)
            if include_global:
                stmt = stmt.where(
                    self.model.company_id.in_([GLOBAL_COMPANY_ID, cid])  # type: ignore[attr-defined]
                )
            else:
                stmt = stmt.where(self.model.company_id == cid)  # type: ignore[attr-defined]
        if not include_deleted and hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at == DELETED_AT_ZERO)  # type: ignore[attr-defined]
        return stmt

    def get_by_id(
        self,
        record_id: int,
        *,
        company_id: int | None = None,
        include_global: bool = False,
        include_deleted: bool = False,
    ) -> ModelT | None:
        stmt = self.base_query(
            company_id=company_id,
            include_global=include_global,
            include_deleted=include_deleted,
        ).where(self.model.id == record_id)
        return db.session.scalars(stmt).first()

    def paginate(
        self,
        stmt: Select[tuple[ModelT]],
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ModelT], int]:
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(db.session.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        items = list(db.session.scalars(stmt.offset(offset).limit(page_size)).all())
        return items, total

    def add(self, instance: ModelT) -> ModelT:
        db.session.add(instance)
        return instance
