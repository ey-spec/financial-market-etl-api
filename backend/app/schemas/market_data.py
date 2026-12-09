from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class DailyPriceItem(BaseModel):
    symbol: str
    exchange: str
    currency: str | None = None
    trade_date: date
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float
    adjusted_close: float | None = None
    volume: int | None = None
    daily_return: float | None = None
    cumulative_return: float | None = None
    ma_short: float | None = None
    ma_long: float | None = None
    vol_avg_short: float | None = None
    vol_avg_long: float | None = None
    volatility_long: float | None = None
    rolling_high_long: float | None = None
    rolling_low_long: float | None = None
    has_missing_values: bool
    is_preliminary: bool


class SymbolPricesResponse(BaseModel):
    symbol: str
    start_date: date
    end_date: date
    include_preliminary: bool
    short_window: int
    long_window: int
    items: list[DailyPriceItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    as_of: datetime | None = None


class MarketDataResponse(BaseModel):
    items: list[DailyPriceItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    short_window: int
    long_window: int
    as_of: datetime | None = None
