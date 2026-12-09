from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.analytics import TopMoverItem
from app.schemas.market_data import DailyPriceItem
from app.schemas.pipeline import PipelineRunItem


class OverviewKPIs(BaseModel):
    total_active_symbols: int = Field(ge=0)
    total_historical_records: int = Field(ge=0)
    latest_trading_date: date | None = None
    latest_final_trading_date: date | None = None
    latest_pipeline_run: PipelineRunItem | None = None
    total_rows_loaded_latest_run: int = Field(ge=0)
    overall_data_quality_status: str


class OverviewResponse(BaseModel):
    kpis: OverviewKPIs
    top_gainers: list[TopMoverItem]
    top_losers: list[TopMoverItem]
    latest_records: list[DailyPriceItem]
    latest_records_total: int = Field(ge=0)
    as_of: datetime | None = None


class MarketTrendPoint(BaseModel):
    trade_date: date
    close: float
    normalized_return: float = Field(
        description="Cumulative return fraction from the symbol's first observation in the selected window."
    )
    is_preliminary: bool


class MarketTrendSeries(BaseModel):
    symbol: str
    base_date: date | None = None
    base_close: float | None = None
    points: list[MarketTrendPoint]


class MarketTrendResponse(BaseModel):
    start_date: date
    end_date: date
    include_preliminary: bool
    series: list[MarketTrendSeries]
    as_of: datetime | None = None
