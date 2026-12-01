"""Request lifecycle hooks: TraceID, latency logging, and slow SQL monitoring."""

from __future__ import annotations

import logging
import time
import uuid

from flask import Flask, Response, g, request
from sqlalchemy import event

from app.core.context import RequestContext, set_context
from app.extensions import db

logger = logging.getLogger(__name__)


def register_middlewares(app: Flask) -> None:
    """Register before/after request hooks and SQLAlchemy slow query listeners."""

    @app.before_request
    def _before_request() -> None:
        trace_id = request.headers.get("X-Trace-ID") or uuid.uuid4().hex
        g.trace_id = trace_id
        g.request_start_time = time.perf_counter()
        set_context(RequestContext(trace_id=trace_id))

    @app.after_request
    def _after_request(response: Response) -> Response:
        trace_id = getattr(g, "trace_id", "")
        if trace_id:
            response.headers["X-Trace-ID"] = trace_id

        start_time = getattr(g, "request_start_time", None)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2) if start_time else 0.0
        response.headers["X-Response-Time-Ms"] = str(elapsed_ms)

        logger.info(
            "HTTP %s %s -> %s (%.2fms)",
            request.method,
            request.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    with app.app_context():
        engine = db.engine
        threshold_ms = int(app.config.get("SLOW_QUERY_THRESHOLD_MS", 500))

        if not getattr(engine, "_xc_slow_query_registered", False):

            @event.listens_for(engine, "before_cursor_execute")
            def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
                conn.info.setdefault("query_start_time", []).append(time.perf_counter())

            @event.listens_for(engine, "after_cursor_execute")
            def _after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
                starts = conn.info.get("query_start_time")
                if not starts:
                    return
                elapsed_ms = (time.perf_counter() - starts.pop(-1)) * 1000
                if elapsed_ms >= threshold_ms:
                    logger.warning(
                        "Slow SQL detected (%.2fms >= %dms): %s",
                        elapsed_ms,
                        threshold_ms,
                        " ".join(statement.split())[:500],
                    )

            engine._xc_slow_query_registered = True  # type: ignore[attr-defined]
