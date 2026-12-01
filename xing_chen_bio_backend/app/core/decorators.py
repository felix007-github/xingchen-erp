"""Authentication, RBAC permission, and Pydantic validation decorators.

Each decorator attaches OpenAPI metadata attributes onto the view function so
`app.core.openapi` can automatically generate accurate Swagger / OpenAPI 3.0 docs.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any, TypeVar

from flask import g, request
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request
from pydantic import BaseModel

from app.core.context import get_context, populate_context_from_claims
from app.core.exceptions import AuthError, PermissionDeniedError

SchemaT = TypeVar("SchemaT", bound=BaseModel)


def require_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Verify Bearer JWT and populate tenant/operator RequestContext."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            verify_jwt_in_request()
        except Exception as exc:
            raise AuthError(f"认证失败: {exc}") from exc

        identity = get_jwt_identity()
        claims = get_jwt()
        if identity is None or claims.get("company_id") is None:
            raise AuthError("无效的身份令牌")

        populate_context_from_claims(claims, identity)
        return fn(*args, **kwargs)

    wrapper._openapi_auth = True  # type: ignore[attr-defined]
    return wrapper


def require_perm(permission: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Require authenticated user with a specific permission code (e.g. 'order:write')."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        @require_auth
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            ctx = get_context()
            if not ctx.has_permission(permission):
                raise PermissionDeniedError(f"缺少操作权限: {permission}")
            return fn(*args, **kwargs)

        wrapper._openapi_auth = True  # type: ignore[attr-defined]
        wrapper._openapi_perm = permission  # type: ignore[attr-defined]
        return wrapper

    return decorator


def validate_body(schema_cls: type[SchemaT]) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Parse and validate JSON request body with a Pydantic v2 model, storing in g.body."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            raw = request.get_json(silent=True) or {}
            g.body = schema_cls.model_validate(raw)
            return fn(*args, **kwargs)

        wrapper._openapi_body = schema_cls  # type: ignore[attr-defined]
        return wrapper

    return decorator


def validate_query(schema_cls: type[SchemaT]) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Parse and validate query string parameters with a Pydantic v2 model, storing in g.query."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            raw = request.args.to_dict(flat=True)
            g.query = schema_cls.model_validate(raw)
            return fn(*args, **kwargs)

        wrapper._openapi_query = schema_cls  # type: ignore[attr-defined]
        return wrapper

    return decorator
