"""Authentication, RBAC management, audit logging, and row-level data-scope filtering."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from flask_jwt_extended import create_access_token, create_refresh_token
from sqlalchemy import Select, delete, func, select

from app.core.constants import DELETED_AT_ZERO, DataScope
from app.core.context import RequestContext, get_trace_id
from app.core.exceptions import AuthError, ConflictError, NotFoundError, PermissionDeniedError
from app.extensions import db
from app.models.auth import AuditLog, Permission, Role, RolePermission, UserAccount, UserRole
from app.models.org import Company, Employee, EmployeeShopCharge
from app.schemas.auth import (
    AuditLogQuerySchema,
    PermissionCreateSchema,
    RoleCreateSchema,
    RoleUpdateSchema,
    UserCreateSchema,
    UserUpdateSchema,
)
from app.utils.date_util import today_utc


class AuthService:
    """Handles login, token generation, RBAC management, audit trail, and data scope queries."""

    @staticmethod
    def record_audit(
        *,
        company_id: int,
        operator_id: int | None,
        module: str,
        action: str,
        biz_id: str | int = "",
        detail: dict[str, Any] | None = None,
        commit: bool = False,
    ) -> AuditLog:
        log = AuditLog(
            company_id=company_id,
            operator_id=operator_id,
            module=module,
            action=action,
            biz_id=str(biz_id),
            trace_id=get_trace_id(),
            detail_json=json.dumps(detail, ensure_ascii=False, default=str) if detail else None,
        )
        db.session.add(log)
        if commit:
            db.session.commit()
        return log

    @staticmethod
    def bootstrap_company_admin(
        *,
        company_code: str,
        company_name: str,
        username: str,
        password: str,
        employee_name: str = "系统管理员",
    ) -> dict[str, Any]:
        existing = db.session.scalars(
            select(Company).where(
                Company.company_code == company_code,
                Company.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if existing is not None:
            raise ConflictError(f"公司编码 {company_code} 已存在")

        company = Company(
            company_code=company_code,
            company_name=company_name,
            short_name=company_name[:100],
            status=1,
        )
        db.session.add(company)
        db.session.flush()

        employee = Employee(company_id=company.id, name=employee_name, status=1)
        db.session.add(employee)
        db.session.flush()

        user = UserAccount(
            company_id=company.id,
            username=username,
            employee_id=employee.id,
            is_super_admin=1,
            data_scope=DataScope.COMPANY.value,
            status=1,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        return {
            "company": company.to_dict(),
            "employee": employee.to_dict(),
            "user": user.to_dict(exclude={"password_hash"}),
        }

    @staticmethod
    def _build_claims(user: UserAccount) -> dict[str, Any]:
        role_rows = db.session.scalars(
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(
                UserRole.company_id == user.company_id,
                UserRole.user_id == user.id,
                Role.deleted_at == DELETED_AT_ZERO,
            )
        ).all()
        role_codes = [r.role_code for r in role_rows]
        role_ids = [r.id for r in role_rows]

        perm_codes: set[str] = set()
        if user.is_super_admin:
            perm_codes.add("*")
        elif role_ids:
            perms = db.session.scalars(
                select(Permission.perm_code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(
                    RolePermission.company_id == user.company_id,
                    RolePermission.role_id.in_(role_ids),
                )
            ).all()
            perm_codes.update(perms)

        shop_ids: list[int] = []
        if user.employee_id is not None:
            today = today_utc()
            shop_ids = list(
                db.session.scalars(
                    select(EmployeeShopCharge.shop_id).where(
                        EmployeeShopCharge.company_id == user.company_id,
                        EmployeeShopCharge.employee_id == user.employee_id,
                        EmployeeShopCharge.is_valid == 1,
                        EmployeeShopCharge.deleted_at == DELETED_AT_ZERO,
                        EmployeeShopCharge.start_date <= today,
                        (EmployeeShopCharge.end_date.is_(None))
                        | (EmployeeShopCharge.end_date >= today),
                    )
                ).all()
            )

        return {
            "company_id": user.company_id,
            "employee_id": user.employee_id,
            "username": user.username,
            "roles": role_codes,
            "permissions": sorted(perm_codes),
            "data_scope": user.data_scope,
            "shop_ids": shop_ids,
            "is_super_admin": bool(user.is_super_admin),
        }

    @classmethod
    def login(cls, *, company_code: str, username: str, password: str) -> dict[str, Any]:
        company = db.session.scalars(
            select(Company).where(
                Company.company_code == company_code,
                Company.status == 1,
                Company.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if company is None:
            raise AuthError("公司编码不存在或已停用")

        user = db.session.scalars(
            select(UserAccount).where(
                UserAccount.company_id == company.id,
                UserAccount.username == username,
                UserAccount.status == 1,
                UserAccount.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if user is None or not user.check_password(password):
            raise AuthError("用户名或密码错误")

        user.last_login_at = datetime.now().replace(microsecond=0)
        cls.record_audit(
            company_id=company.id,
            operator_id=user.employee_id,
            module="auth",
            action="login",
            biz_id=user.id,
        )
        db.session.commit()

        claims = cls._build_claims(user)
        identity = str(user.id)
        access_token = create_access_token(identity=identity, additional_claims=claims)
        refresh_token = create_refresh_token(identity=identity, additional_claims=claims)
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": {
                "id": user.id,
                "username": user.username,
                "company_id": user.company_id,
                "company_code": company.company_code,
                "company_name": company.company_name,
                "employee_id": user.employee_id,
                "roles": claims["roles"],
                "permissions": claims["permissions"],
                "data_scope": claims["data_scope"],
                "shop_ids": claims["shop_ids"],
                "is_super_admin": bool(user.is_super_admin),
            },
        }

    @classmethod
    def refresh(cls, *, user_id: int) -> dict[str, Any]:
        user = db.session.scalars(
            select(UserAccount).where(
                UserAccount.id == user_id,
                UserAccount.status == 1,
                UserAccount.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if user is None:
            raise AuthError("用户不存在或已禁用")
        claims = cls._build_claims(user)
        access_token = create_access_token(identity=str(user.id), additional_claims=claims)
        return {"access_token": access_token}

    # --- RBAC User / Role / Permission CRUD ---

    @classmethod
    def create_user(cls, *, company_id: int, payload: UserCreateSchema) -> dict[str, Any]:
        exists = db.session.scalars(
            select(UserAccount).where(
                UserAccount.company_id == company_id,
                UserAccount.username == payload.username,
                UserAccount.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if exists is not None:
            raise ConflictError(f"用户名 {payload.username} 已存在")

        user = UserAccount(
            company_id=company_id,
            username=payload.username,
            employee_id=payload.employee_id,
            data_scope=payload.data_scope.value,
            is_super_admin=payload.is_super_admin,
            status=1,
        )
        user.set_password(payload.password)
        db.session.add(user)
        db.session.flush()

        for role_id in set(payload.role_ids):
            db.session.add(UserRole(company_id=company_id, user_id=user.id, role_id=role_id))
        db.session.commit()
        return user.to_dict(exclude={"password_hash"})

    @staticmethod
    def list_users(*, company_id: int) -> list[dict[str, Any]]:
        rows = db.session.scalars(
            select(UserAccount)
            .where(
                UserAccount.company_id == company_id,
                UserAccount.deleted_at == DELETED_AT_ZERO,
            )
            .order_by(UserAccount.id.desc())
        ).all()
        return [r.to_dict(exclude={"password_hash"}) for r in rows]

    @staticmethod
    def update_user(
        *, company_id: int, user_id: int, payload: UserUpdateSchema
    ) -> dict[str, Any]:
        user = db.session.scalars(
            select(UserAccount).where(
                UserAccount.id == user_id,
                UserAccount.company_id == company_id,
                UserAccount.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if user is None:
            raise NotFoundError("账号不存在")
        if payload.employee_id is not None:
            user.employee_id = payload.employee_id
        if payload.data_scope is not None:
            user.data_scope = payload.data_scope.value
        if payload.status is not None:
            user.status = payload.status
        if payload.new_password:
            user.set_password(payload.new_password)
        db.session.commit()
        return user.to_dict(exclude={"password_hash"})

    @staticmethod
    def delete_user(*, company_id: int, user_id: int) -> None:
        user = db.session.scalars(
            select(UserAccount).where(
                UserAccount.id == user_id,
                UserAccount.company_id == company_id,
                UserAccount.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if user is None:
            raise NotFoundError("账号不存在")
        user.status = 0
        user.soft_delete()
        db.session.commit()

    @staticmethod
    def create_role(*, company_id: int, payload: RoleCreateSchema) -> dict[str, Any]:
        exists = db.session.scalars(
            select(Role).where(
                Role.company_id == company_id,
                Role.role_code == payload.role_code,
                Role.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if exists is not None:
            raise ConflictError(f"角色编码 {payload.role_code} 已存在")
        role = Role(
            company_id=company_id,
            role_code=payload.role_code,
            role_name=payload.role_name,
            data_scope=payload.data_scope.value,
            remark=payload.remark,
        )
        db.session.add(role)
        db.session.commit()
        return role.to_dict()

    @staticmethod
    def list_roles(*, company_id: int) -> list[dict[str, Any]]:
        rows = db.session.scalars(
            select(Role).where(Role.company_id == company_id, Role.deleted_at == DELETED_AT_ZERO)
        ).all()
        return [r.to_dict() for r in rows]

    @staticmethod
    def update_role(
        *, company_id: int, role_id: int, payload: RoleUpdateSchema
    ) -> dict[str, Any]:
        role = db.session.scalars(
            select(Role).where(
                Role.id == role_id,
                Role.company_id == company_id,
                Role.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if role is None:
            raise NotFoundError("角色不存在")
        if payload.role_name is not None:
            role.role_name = payload.role_name
        if payload.data_scope is not None:
            role.data_scope = payload.data_scope.value
        if payload.remark is not None:
            role.remark = payload.remark
        db.session.commit()
        return role.to_dict()

    @staticmethod
    def delete_role(*, company_id: int, role_id: int) -> None:
        role = db.session.scalars(
            select(Role).where(
                Role.id == role_id,
                Role.company_id == company_id,
                Role.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if role is None:
            raise NotFoundError("角色不存在")
        role.soft_delete()
        db.session.commit()

    @staticmethod
    def create_permission(*, payload: PermissionCreateSchema) -> dict[str, Any]:
        exists = db.session.scalars(
            select(Permission).where(Permission.perm_code == payload.perm_code)
        ).first()
        if exists is not None:
            raise ConflictError(f"权限码 {payload.perm_code} 已存在")
        perm = Permission(**payload.model_dump())
        db.session.add(perm)
        db.session.commit()
        return perm.to_dict()

    @staticmethod
    def list_permissions() -> list[dict[str, Any]]:
        rows = db.session.scalars(select(Permission).order_by(Permission.id.asc())).all()
        return [r.to_dict() for r in rows]

    @staticmethod
    def assign_user_roles(*, company_id: int, user_id: int, role_ids: list[int]) -> dict[str, Any]:
        user = db.session.scalars(
            select(UserAccount).where(
                UserAccount.id == user_id,
                UserAccount.company_id == company_id,
                UserAccount.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if user is None:
            raise NotFoundError("账号不存在")
        db.session.execute(
            delete(UserRole).where(
                UserRole.company_id == company_id, UserRole.user_id == user_id
            )
        )
        unique_ids = sorted(set(role_ids))
        for rid in unique_ids:
            db.session.add(UserRole(company_id=company_id, user_id=user_id, role_id=rid))
        db.session.commit()
        return {"user_id": user_id, "role_ids": unique_ids}

    @staticmethod
    def assign_role_permissions(
        *, company_id: int, role_id: int, permission_ids: list[int]
    ) -> dict[str, Any]:
        role = db.session.scalars(
            select(Role).where(
                Role.id == role_id,
                Role.company_id == company_id,
                Role.deleted_at == DELETED_AT_ZERO,
            )
        ).first()
        if role is None:
            raise NotFoundError("角色不存在")
        db.session.execute(
            delete(RolePermission).where(
                RolePermission.company_id == company_id,
                RolePermission.role_id == role_id,
            )
        )
        unique_ids = sorted(set(permission_ids))
        for pid in unique_ids:
            db.session.add(
                RolePermission(company_id=company_id, role_id=role_id, permission_id=pid)
            )
        db.session.commit()
        return {"role_id": role_id, "permission_ids": unique_ids}

    @staticmethod
    def list_audit_logs(
        *, company_id: int, query: AuditLogQuerySchema
    ) -> tuple[list[dict[str, Any]], int]:
        stmt = select(AuditLog).where(AuditLog.company_id == company_id)
        if query.module:
            stmt = stmt.where(AuditLog.module == query.module)
        if query.action:
            stmt = stmt.where(AuditLog.action == query.action)
        if query.biz_id:
            stmt = stmt.where(AuditLog.biz_id == query.biz_id)
        total = int(db.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        offset = (query.page - 1) * query.page_size
        rows = db.session.scalars(
            stmt.order_by(AuditLog.id.desc()).offset(offset).limit(query.page_size)
        ).all()
        return [r.to_dict() for r in rows], total

    @staticmethod
    def apply_data_scope_filter(
        stmt: Select[Any],
        *,
        ctx: RequestContext,
        employee_col: Any = None,
        shop_col: Any = None,
    ) -> Select[Any]:
        """Apply row-level data permission filtering (SELF / SHOP / COMPANY)."""
        if ctx.is_super_admin or ctx.data_scope == DataScope.COMPANY.value:
            return stmt
        if ctx.data_scope == DataScope.SHOP.value and shop_col is not None:
            if not ctx.shop_ids:
                return stmt.where(shop_col == -1)
            return stmt.where(shop_col.in_(ctx.shop_ids))
        if ctx.data_scope == DataScope.SELF.value and employee_col is not None:
            if ctx.employee_id is None:
                return stmt.where(employee_col == -1)
            return stmt.where(employee_col == ctx.employee_id)
        return stmt

    @staticmethod
    def assert_record_in_scope(
        *,
        ctx: RequestContext,
        employee_id: int | None = None,
        shop_id: int | None = None,
    ) -> None:
        """Prevent horizontal IDOR on single-record detail/mutation endpoints."""
        if ctx.is_super_admin or ctx.data_scope == DataScope.COMPANY.value:
            return
        if ctx.data_scope == DataScope.SHOP.value:
            if shop_id is None or shop_id not in ctx.shop_ids:
                raise PermissionDeniedError("无权访问非负责店铺的业务单据")
            return
        if ctx.data_scope == DataScope.SELF.value:
            if ctx.employee_id is None or employee_id != ctx.employee_id:
                raise PermissionDeniedError("无权访问非本人归属的业务单据")
