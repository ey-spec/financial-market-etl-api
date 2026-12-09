from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_analytics_service
from app.schemas.analytics import (
    BestWorstDaysResponse,
    MonthlyVolumeResponse,
    RollingReturnsResponse,
    TopMoversResponse,
    VolumeStatsResponse,
)
from app.services.analytics_service import FinancialAnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/top-movers", response_model=TopMoversResponse, summary="Get top gainers and losers over the last 30 days")
def get_top_movers(
    n: int = Query(default=5, ge=1, le=50),
    service: FinancialAnalyticsService = Depends(get_analytics_service),
) -> TopMoversResponse:
    return service.get_top_movers(n=n)


@router.get("/monthly-volume", response_model=MonthlyVolumeResponse, summary="Get monthly volume analytics per symbol")
def get_monthly_volume(
    symbol: str | None = Query(default=None),
    from_month: date | None = Query(default=None),
    to_month: date | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: FinancialAnalyticsService = Depends(get_analytics_service),
) -> MonthlyVolumeResponse:
    return service.get_monthly_volume(
        symbol=symbol,
        from_month=from_month,
        to_month=to_month,
        limit=limit,
        offset=offset,
    )


@router.get("/best-worst-days", response_model=BestWorstDaysResponse, summary="Get top 5 best and worst daily returns")
def get_best_worst_days(
    symbol: str | None = Query(default=None),
    service: FinancialAnalyticsService = Depends(get_analytics_service),
) -> BestWorstDaysResponse:
    return service.get_best_worst_days(symbol=symbol)


@router.get("/volume-stats", response_model=VolumeStatsResponse, summary="Get per-symbol volume summary statistics")
def get_volume_stats(
    symbol: str | None = Query(default=None),
    service: FinancialAnalyticsService = Depends(get_analytics_service),
) -> VolumeStatsResponse:
    return service.get_volume_stats(symbol=symbol)


@router.get("/rolling-returns", response_model=RollingReturnsResponse, summary="Get 7-row and 30-row rolling returns")
def get_rolling_returns(
    symbol: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: FinancialAnalyticsService = Depends(get_analytics_service),
) -> RollingReturnsResponse:
    return service.get_rolling_returns(
        symbol=symbol,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
