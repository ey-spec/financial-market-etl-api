from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_market_data_service, get_symbol_service
from app.schemas.market_data import SymbolPricesResponse
from app.schemas.symbol import ExchangeListResponse, SymbolDetailResponse, SymbolListResponse
from app.services.market_data_service import MarketDataService
from app.services.symbols_service import SymbolService

router = APIRouter(prefix="/symbols", tags=["Symbols"])


@router.get("", response_model=SymbolListResponse, summary="List configured market symbols")
def list_symbols(
    exchange: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: SymbolService = Depends(get_symbol_service),
) -> SymbolListResponse:
    return service.list_symbols(
        exchange=exchange,
        is_active=is_active,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/exchanges", response_model=ExchangeListResponse, summary="List distinct exchanges")
def list_exchanges(
    service: SymbolService = Depends(get_symbol_service),
) -> ExchangeListResponse:
    return service.list_exchanges()


@router.get("/{symbol}", response_model=SymbolDetailResponse, summary="Get single symbol metadata")
def get_symbol_detail(
    symbol: str,
    service: SymbolService = Depends(get_symbol_service),
) -> SymbolDetailResponse:
    return service.get_symbol_detail(symbol)


@router.get(
    "/{symbol}/prices",
    response_model=SymbolPricesResponse,
    summary="Get daily prices and metrics for a symbol",
)
def get_symbol_prices(
    symbol: str,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    include_preliminary: bool = Query(default=False),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=1000, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: MarketDataService = Depends(get_market_data_service),
) -> SymbolPricesResponse:
    return service.get_symbol_prices(
        symbol=symbol,
        start_date=start_date,
        end_date=end_date,
        include_preliminary=include_preliminary,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
