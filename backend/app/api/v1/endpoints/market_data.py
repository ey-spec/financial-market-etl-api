from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.core.dependencies import get_market_data_service
from app.schemas.market_data import MarketDataResponse
from app.services.market_data_service import MarketDataService

router = APIRouter(prefix="/market-data", tags=["Market Data"])


@router.get("", response_model=MarketDataResponse, summary="Search, filter, sort, and paginate daily market data")
def query_market_data(
    symbols: list[str] | None = Query(default=None),
    exchange: str | None = Query(default=None),
    search: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    include_preliminary: bool = Query(default=False),
    sort_by: str = Query(default="trade_date"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    limit: int = Query(default=50, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: MarketDataService = Depends(get_market_data_service),
) -> MarketDataResponse:
    return service.query_market_data(
        symbols=symbols,
        exchange=exchange,
        search=search,
        start_date=start_date,
        end_date=end_date,
        include_preliminary=include_preliminary,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@router.get("/export", summary="Export filtered market data as CSV")
def export_market_data_csv(
    symbols: list[str] | None = Query(default=None),
    exchange: str | None = Query(default=None),
    search: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    include_preliminary: bool = Query(default=False),
    sort_by: str = Query(default="trade_date"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    service: MarketDataService = Depends(get_market_data_service),
) -> Response:
    csv_body = service.export_market_data_csv(
        symbols=symbols,
        exchange=exchange,
        search=search,
        start_date=start_date,
        end_date=end_date,
        include_preliminary=include_preliminary,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="market_data_export.csv"'},
    )
