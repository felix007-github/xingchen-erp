"""Tmall / Taobao open platform adapter (order pull & stock sync)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from app.integrations.platform_1688 import PlatformOrderDTO


class PlatformTmallClient:
    """Tmall ERP integration client stub."""

    def __init__(self, app_key: str = "", app_secret: str = "", session_key: str = "") -> None:
        self.app_key = app_key
        self.app_secret = app_secret
        self.session_key = session_key

    def pull_orders(self, *, start_time: datetime, end_time: datetime) -> list[PlatformOrderDTO]:
        return []

    def sync_inventory(self, *, platform_sku_id: str, qty_available: Decimal) -> dict[str, Any]:
        return {
            "platform": "tmall",
            "platform_sku_id": platform_sku_id,
            "qty_available": str(qty_available),
            "synced": True,
        }
