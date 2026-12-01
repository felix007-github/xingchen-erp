"""Scheduled task: pull orders from 1688 / TMALL / DOUYIN shops."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from sqlalchemy import select

from app.core.constants import DELETED_AT_ZERO, PlatformType
from app.extensions import db
from app.integrations.platform_1688 import Platform1688Client
from app.integrations.platform_douyin import PlatformDouyinClient
from app.integrations.platform_tmall import PlatformTmallClient
from app.models.org import Shop
from app.tasks.celery_app import celery
from app.utils.date_util import utcnow

logger = logging.getLogger(__name__)


@celery.task(name="app.tasks.order_sync.sync_all_store_orders")
def sync_all_store_orders(lookback_minutes: int = 30) -> dict[str, Any]:
    """Pull recent orders for all active e-commerce shops."""
    end_time = utcnow()
    start_time = end_time - timedelta(minutes=lookback_minutes)

    shops = db.session.scalars(
        select(Shop).where(
            Shop.status == 1,
            Shop.deleted_at == DELETED_AT_ZERO,
            Shop.platform.in_(
                [
                    PlatformType.ALIBABA_1688.value,
                    PlatformType.TMALL.value,
                    PlatformType.DOUYIN.value,
                ]
            ),
        )
    ).all()

    pulled = 0
    for shop in shops:
        if shop.platform == PlatformType.ALIBABA_1688.value:
            orders = Platform1688Client().pull_orders(start_time=start_time, end_time=end_time)
        elif shop.platform == PlatformType.TMALL.value:
            orders = PlatformTmallClient().pull_orders(start_time=start_time, end_time=end_time)
        else:
            orders = PlatformDouyinClient().pull_orders(start_time=start_time, end_time=end_time)
        pulled += len(orders)
        logger.info("Shop %s (%s) synced %d orders", shop.shop_name, shop.platform, len(orders))

    return {"shops_checked": len(shops), "orders_pulled": pulled}
