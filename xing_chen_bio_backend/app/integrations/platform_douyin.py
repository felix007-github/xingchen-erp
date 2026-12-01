"""Douyin (抖店) open platform adapter."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.integrations.platform_1688 import PlatformOrderDTO


class PlatformDouyinClient:
    """Douyin Shop ERP integration client stub."""

    def __init__(self, app_key: str = "", app_secret: str = "", shop_id: str = "") -> None:
        self.app_key = app_key
        self.app_secret = app_secret
        self.shop_id = shop_id

    def pull_orders(self, *, start_time: datetime, end_time: datetime) -> list[PlatformOrderDTO]:
        return []

    def push_logistics(
        self,
        *,
        external_order_no: str,
        carrier_code: str,
        tracking_no: str,
    ) -> dict[str, Any]:
        return {
            "platform": "douyin",
            "external_order_no": external_order_no,
            "carrier_code": carrier_code,
            "tracking_no": tracking_no,
            "synced": True,
        }
