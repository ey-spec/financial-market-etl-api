from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class SymbolItem(BaseModel):
    symbol_id: int
    symbol: str
    name: str | None = None
    exchange: str
    mic_code: str | None = None
    currency: str | None = None
    exchange_timezone: str | None = None
    instrument_type: str | None = None
    primary_provider: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    last_loaded_date: date | None = None
    latest_trade_date: date | None = None


class SymbolListResponse(BaseModel):
    items: list[SymbolItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    exchanges: list[str] = Field(default_factory=list)
    as_of: datetime | None = None


class SymbolDetailResponse(BaseModel):
    symbol: SymbolItem
    as_of: datetime | None = None


class ExchangeListResponse(BaseModel):
    exchanges: list[str]


SortOrder = Literal["asc", "desc"]
