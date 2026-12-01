"""Unified HTTP JSON response helpers and serialization utilities."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from flask import Response, g, jsonify
from pydantic import BaseModel


def serialize_value(value: Any) -> Any:
    """Recursively convert rich Python / ORM / Pydantic objects to JSON-safe primitives."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, BaseModel):
        return serialize_value(value.model_dump(mode="python"))
    if isinstance(value, dict):
        return {str(k): serialize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [serialize_value(item) for item in value]
    if hasattr(value, "to_dict") and callable(value.to_dict):
        return serialize_value(value.to_dict())
    return str(value)


def _current_trace_id() -> str | None:
    return getattr(g, "trace_id", None)


def ok(
    data: Any = None,
    *,
    message: str = "ok",
    code: int = 0,
    status_code: int = 200,
) -> tuple[Response, int]:
    payload = {
        "code": code,
        "message": message,
        "data": serialize_value(data),
        "trace_id": _current_trace_id(),
    }
    return jsonify(payload), status_code


def fail(
    message: str = "error",
    *,
    code: int = 40000,
    status_code: int = 400,
    details: Any = None,
) -> tuple[Response, int]:
    payload: dict[str, Any] = {
        "code": code,
        "message": message,
        "data": None,
        "trace_id": _current_trace_id(),
    }
    if details is not None:
        payload["details"] = serialize_value(details)
    return jsonify(payload), status_code


def paginate(
    items: list[Any],
    *,
    total: int,
    page: int,
    page_size: int,
    message: str = "ok",
) -> tuple[Response, int]:
    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
    return ok(
        {
            "items": serialize_value(items),
            "pagination": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
            },
        },
        message=message,
    )
