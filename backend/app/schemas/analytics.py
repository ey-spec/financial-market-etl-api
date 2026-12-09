from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class TopMoverItem(BaseModel):
    symbol_id: int
    symbol: str
    name: str | None = None
    exchange: str
    currency: str | None = None
    period_start: date
    period_end: date
    start_close: float
    end_close: float
    period_return: float = Field(description="Period return as a decimal fraction (0.05 = 5%)")
    rows_in_period: int
    gainer_rank: int
    loser_rank: int


class TopMoversResponse(BaseModel):
    n: int
    gainers: list[TopMoverItem]
    losers: list[TopMoverItem]
    as_of: datetime | None = None


class MonthlyVolumeItem(BaseModel):
    symbol_id: int
    symbol: str
    month_start: date
    avg_volume: float
    min_volume: int | None = None
    max_volume: int | None = None
    trading_days: int
    prev_month_avg_volume: float | None = None
    change_vs_prev_month: float | None = Field(
        default=None,
        description="Fractional change vs previous month average volume (0.10 = +10%).",
    )


class MonthlyVolumeResponse(BaseModel):
    items: list[MonthlyVolumeItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    volume_comparability_note: str = (
        "Trading volumes are only directly comparable within the same symbol across time."
    )
    as_of: datetime | None = None


class BestWorstDayItem(BaseModel):
    symbol_id: int
    symbol: str
    trade_date: date
    daily_return: float
    best_rank: int
    worst_rank: int
    bucket: str


class BestWorstDaysResponse(BaseModel):
    symbol: str | None = None
    items: list[BestWorstDayItem]
    best_days: list[BestWorstDayItem]
    worst_days: list[BestWorstDayItem]
    as_of: datetime | None = None


class VolumeStatsItem(BaseModel):
    symbol_id: int
    symbol: str
    avg_volume: float
    min_volume: int
    max_volume: int
    trading_days: int


class VolumeStatsResponse(BaseModel):
    items: list[VolumeStatsItem]
    volume_comparability_note: str = (
        "Trading volumes are only directly comparable within the same symbol across time."
    )
    as_of: datetime | None = None


class RollingReturnItem(BaseModel):
    symbol: str
    trade_date: date
    close: float
    rolling_return_7d: float | None = None
    rolling_return_30d: float | None = None


class RollingReturnsResponse(BaseModel):
    items: list[RollingReturnItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    as_of: datetime | None = None
