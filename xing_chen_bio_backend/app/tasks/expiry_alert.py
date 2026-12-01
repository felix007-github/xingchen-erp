"""Scheduled task: daily scan of near-expiry raw material batches."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select

from app.core.constants import DELETED_AT_ZERO
from app.extensions import db
from app.models.org import Company
from app.services.inventory_service import InventoryService
from app.tasks.celery_app import celery

logger = logging.getLogger(__name__)


@celery.task(name="app.tasks.expiry_alert.scan_near_expiry_batches")
def scan_near_expiry_batches(warning_days: int = 90) -> dict[str, Any]:
    """Scan all active tenant companies for batches nearing `expire_date`."""
    service = InventoryService()
    companies = db.session.scalars(
        select(Company).where(
            Company.status == 1,
            Company.deleted_at == DELETED_AT_ZERO,
        )
    ).all()

    summary: dict[str, int] = {}
    for company in companies:
        alerts = service.list_expiry_alerts(company_id=company.id, warning_days=warning_days)
        key = company.company_code or str(company.id)
        summary[key] = len(alerts)
        if alerts:
            logger.warning(
                "Company %s has %d near-expiry/expired batches (threshold=%d days)",
                key,
                len(alerts),
                warning_days,
            )
    return {"warning_days": warning_days, "alerts_by_company": summary}
