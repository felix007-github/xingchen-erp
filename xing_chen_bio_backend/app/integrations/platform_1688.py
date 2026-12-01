"""1688 open platform adapter (order pull & tracking push)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class PlatformOrderDTO:
    """Normalized order payload across all external platforms."""

    platform: str
    external_order_no: str
    buyer_nick: str
    order_time: datetime
    total_amount: str
    items: list[dict[str, Any]]
    raw: dict[str, Any]


class Platform1688Client:
    """1688 ERP integration client stub."""

    def __init__(self, app_key: str = "", app_secret: str = "", access_token: str = "") -> None:
        self.app_key = app_key
        self.app_secret = app_secret
        self.access_token = access_token

    def pull_orders(self, *, start_time: datetime, end_time: datetime) -> list[PlatformOrderDTO]:
        """Pull updated B2B orders from 1688 Open API within the given time window."""
        return []

    def push_logistics(
        self,
        *,
        external_order_no: str,
        carrier_code: str,
        tracking_no: str,
    ) -> dict[str, Any]:
        """Callback shipping & tracking information to 1688."""
        return {
            "platform": "1688",
            "external_order_no": external_order_no,
            "carrier_code": carrier_code,
            "tracking_no": tracking_no,
            "synced": True,
        }
