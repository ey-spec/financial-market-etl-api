from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_market_data_service, get_overview_service
from app.schemas.overview import MarketTrendResponse, OverviewResponse
from app.services.market_data_service import MarketDataService
from app.services.overview_service import MarketOverviewService

router = APIRouter(prefix="/overview", tags=["Overview"])


@router.get("", response_model=OverviewResponse, summary="Get market overview KPIs, top movers, and latest records")
def get_overview(
    movers_limit: int = Query(default=5, ge=1, le=25),
    records_limit: int = Query(default=15, ge=1, le=100),
    records_offset: int = Query(default=0, ge=0),
    records_sort_by: str = Query(default="trade_date"),
    records_sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    include_preliminary: bool = Query(default=True),
    service: MarketOverviewService = Depends(get_overview_service),
) -> OverviewResponse:
    return service.get_overview(
        movers_limit=movers_limit,
        records_limit=records_limit,
        records_offset=records_offset,
        records_sort_by=records_sort_by,
        records_sort_order=records_sort_order,
        include_preliminary=include_preliminary,
    )


@router.get(
    "/market-trend",
    response_model=MarketTrendResponse,
    summary="Get normalized multi-symbol performance trend",
)
def get_market_trend(
    symbols: list[str] | None = Query(default=None, description="Symbols to compare using normalized returns"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    include_preliminary: bool = Query(default=False),
    service: MarketDataService = Depends(get_market_data_service),
) -> MarketTrendResponse:
    return service.get_normalized_market_trend(
        symbols=symbols,
        start_date=start_date,
        end_date=end_date,
        include_preliminary=include_preliminary,
    )
