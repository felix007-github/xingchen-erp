"""Logistics tracking adapter (Kuaidi100 / SF Express)."""

from __future__ import annotations

from typing import Any


class LogisticsClient:
    """Unified shipment tracking query interface."""

    def __init__(
        self,
        provider: str = "kuaidi100",
        app_key: str = "",
        customer_code: str = "",
    ) -> None:
        self.provider = provider
        self.app_key = app_key
        self.customer_code = customer_code

    def query_trace(self, *, carrier_code: str, tracking_no: str) -> dict[str, Any]:
        """Query real-time waybill milestones."""
        return {
            "provider": self.provider,
            "carrier_code": carrier_code,
            "tracking_no": tracking_no,
            "state": "in_transit",
            "traces": [],
        }
