from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class SymbolRecord:
    symbol_id: int
    symbol: str
    name: str | None
    exchange: str
    mic_code: str | None
    currency: str | None
    exchange_timezone: str | None
    instrument_type: str | None
    primary_provider: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    latest_trade_date: date | None = None
    last_loaded_date: date | None = None
