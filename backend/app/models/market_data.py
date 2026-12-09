from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class DailyPriceRecord:
    symbol: str
    exchange: str
    currency: str | None
    trade_date: date
    open: float | None
    high: float | None
    low: float | None
    close: float
    adjusted_close: float | None
    volume: int | None
    daily_return: float | None
    cumulative_return: float | None
    ma_short: float | None
    ma_long: float | None
    vol_avg_short: float | None
    vol_avg_long: float | None
    volatility_long: float | None
    rolling_high_long: float | None
    rolling_low_long: float | None
    has_missing_values: bool
    is_preliminary: bool


@dataclass(frozen=True)
class OverviewPriceStats:
    total_records: int
    latest_trading_date: date | None
    latest_final_trading_date: date | None


@dataclass(frozen=True)
class NormalizedPricePoint:
    symbol: str
    trade_date: date
    close: float
    is_preliminary: bool
