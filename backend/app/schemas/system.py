from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    timestamp: datetime


class ReadyResponse(BaseModel):
    status: str
    database: str
    as_of: datetime | None = None
    timestamp: datetime


class ApiUsageItem(BaseModel):
    provider: str
    usage_date: date
    credits_used: int
    updated_at: datetime


class SymbolWatermarkItem(BaseModel):
    symbol: str
    exchange: str
    primary_provider: str
    last_loaded_date: date
    run_id: UUID | None = None
    updated_at: datetime


class SystemStatusResponse(BaseModel):
    api_status: str
    database_connected: bool
    database_readiness: str
    database_role: str = "analytics_reader"
    latest_successful_run_id: UUID | None = None
    latest_successful_run_ended_at: datetime | None = None
    latest_successful_run_quality_status: str | None = None
    latest_trading_date: date | None = None
    latest_final_trading_date: date | None = None
    total_active_symbols: int = Field(ge=0)
    total_historical_records: int = Field(ge=0)
    api_usage: list[ApiUsageItem] = Field(default_factory=list)
    watermarks: list[SymbolWatermarkItem] = Field(default_factory=list)
    checked_at: datetime
