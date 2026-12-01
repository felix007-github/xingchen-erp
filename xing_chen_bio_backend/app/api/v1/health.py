"""Health check and readiness probe endpoints."""

from __future__ import annotations

from flask import Blueprint
from sqlalchemy import text

from app.core.response import fail, ok
from app.extensions import db, redis_client

bp = Blueprint("health", __name__, url_prefix="/health")


@bp.get("")
def liveness():
    """Lightweight liveness probe."""
    return ok({"status": "alive"})


@bp.get("/ready")
def readiness():
    """Readiness probe verifying database (and optional Redis) connectivity."""
    db_ok = False
    try:
        db.session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    redis_ok = redis_client.ping() if redis_client.client is not None else None
    payload = {
        "status": "ready" if db_ok else "degraded",
        "database": "up" if db_ok else "down",
        "redis": "up" if redis_ok else ("disabled" if redis_ok is None else "down"),
    }
    if not db_ok:
        return fail("数据库不可用", code=50300, status_code=503, details=payload)
    return ok(payload)
