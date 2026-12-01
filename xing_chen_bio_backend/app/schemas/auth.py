"""Authentication & RBAC schemas."""

from __future__ import annotations

from pydantic import Field

from app.core.constants import DataScope
from app.schemas.base import AppSchema, PaginationQuery


class LoginRequest(AppSchema):
    company_code: str = Field(..., min_length=1, max_length=64)
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class RegisterCompanyAdminRequest(AppSchema):
    company_code: str = Field(..., min_length=2, max_length=64)
    company_name: str = Field(..., min_length=2, max_length=128)
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    employee_name: str = Field(default="系统管理员", max_length=64)


class UserCreateSchema(AppSchema):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    employee_id: int | None = None
    data_scope: DataScope = DataScope.SELF
    is_super_admin: int = Field(default=0, ge=0, le=1)
    role_ids: list[int] = Field(default_factory=list)


class UserUpdateSchema(AppSchema):
    employee_id: int | None = None
    data_scope: DataScope | None = None
    status: int | None = Field(default=None, ge=0, le=1)
    new_password: str | None = Field(default=None, min_length=6, max_length=128)


class RoleCreateSchema(AppSchema):
    role_code: str = Field(..., min_length=2, max_length=64)
    role_name: str = Field(..., min_length=1, max_length=64)
    data_scope: DataScope = DataScope.SELF
    remark: str = ""


class RoleUpdateSchema(AppSchema):
    role_name: str | None = Field(default=None, min_length=1, max_length=64)
    data_scope: DataScope | None = None
    remark: str | None = None


class PermissionCreateSchema(AppSchema):
    perm_code: str = Field(..., min_length=2, max_length=128)
    perm_name: str = Field(..., min_length=1, max_length=128)
    resource: str = Field(..., min_length=1, max_length=64)
    action: str = Field(..., min_length=1, max_length=32)


class AssignIdsSchema(AppSchema):
    ids: list[int] = Field(default_factory=list)


class AuditLogQuerySchema(PaginationQuery):
    module: str | None = None
    action: str | None = None
    biz_id: str | None = None
