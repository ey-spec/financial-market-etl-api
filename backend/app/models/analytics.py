from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class TopMoverRecord:
    symbol_id: int
    symbol: str
    name: str | None
    exchange: str
    currency: str | None
    period_start: date
    period_end: date
    start_close: float
    end_close: float
    period_return: float
    rows_in_period: int
    gainer_rank: int
    loser_rank: int


@dataclass(frozen=True)
class MonthlyVolumeRecord:
    symbol_id: int
    symbol: str
    month_start: date
    avg_volume: float
    min_volume: int | None
    max_volume: int | None
    trading_days: int
    prev_month_avg_volume: float | None
    change_vs_prev_month: float | None


@dataclass(frozen=True)
class BestWorstDayRecord:
    symbol_id: int
    symbol: str
    trade_date: date
    daily_return: float
    best_rank: int
    worst_rank: int
    bucket: str


@dataclass(frozen=True)
class SymbolVolumeStatsRecord:
    symbol_id: int
    symbol: str
    avg_volume: float
    min_volume: int
    max_volume: int
    trading_days: int


@dataclass(frozen=True)
class RollingReturnRecord:
    symbol: str
    trade_date: date
    close: float
    rolling_return_7d: float | None
    rolling_return_30d: float | None
