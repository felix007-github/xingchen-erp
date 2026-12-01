"""Business document number generator (ORD / PO / DN / RN / SMP / ...)."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone


def generate_doc_no(
    prefix: str,
    *,
    seq: int | None = None,
    dt: datetime | None = None,
    seq_width: int = 4,
) -> str:
    """Generate a standardized document number such as ORD202612010001 or ORD20261201A3F9C1."""
    now = dt or datetime.now(timezone.utc)
    date_part = now.strftime("%Y%m%d")
    clean_prefix = prefix.strip().upper()
    if seq is not None:
        suffix = f"{seq:0{seq_width}d}"
    else:
        suffix = secrets.token_hex(3).upper()
    return f"{clean_prefix}{date_part}{suffix}"
