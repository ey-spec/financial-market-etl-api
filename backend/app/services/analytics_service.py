from __future__ import annotations

from datetime import date
from typing import Any

import psycopg

from app.core.exceptions import NotFoundError, ValidationError
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.symbols_repository import SymbolsRepository
from app.repositories.system_repository import SystemRepository
from app.schemas.analytics import (
    BestWorstDayItem,
    BestWorstDaysResponse,
    MonthlyVolumeItem,
    MonthlyVolumeResponse,
    RollingReturnItem,
    RollingReturnsResponse,
    TopMoversResponse,
    VolumeStatsItem,
    VolumeStatsResponse,
)
from app.services._mappers import to_top_mover_item


class FinancialAnalyticsService:
    """Business logic for materialized-view financial analytics and rolling returns."""

    def __init__(
        self,
        *,
        conn: psycopg.Connection[Any],
        symbols_repo: SymbolsRepository,
        analytics_repo: AnalyticsRepository,
        system_repo: SystemRepository,
    ) -> None:
        self._conn = conn
        self._symbols_repo = symbols_repo
        self._analytics_repo = analytics_repo
        self._system_repo = system_repo

    def _validate_optional_symbol(self, symbol: str | None) -> str | None:
        if not symbol:
            return None
        rec = self._symbols_repo.get_symbol(self._conn, symbol)
        if rec is None:
            raise NotFoundError(f"Symbol '{symbol}' was not found", code="symbol_not_found")
        return rec.symbol

    def get_top_movers(self, *, n: int = 5) -> TopMoversResponse:
        if n < 1 or n > 50:
            raise ValidationError("n must be between 1 and 50")
        records = self._analytics_repo.get_top_movers(self._conn)
        gainers = [
            to_top_mover_item(r)
            for r in sorted(records, key=lambda item: (item.gainer_rank, item.symbol))[:n]
        ]
        losers = [
            to_top_mover_item(r)
            for r in sorted(records, key=lambda item: (item.loser_rank, item.symbol))[:n]
        ]
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return TopMoversResponse(n=n, gainers=gainers, losers=losers, as_of=as_of)

    def get_monthly_volume(
        self,
        *,
        symbol: str | None = None,
        from_month: date | None = None,
        to_month: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> MonthlyVolumeResponse:
        resolved_symbol = self._validate_optional_symbol(symbol)
        if from_month is not None and to_month is not None and from_month > to_month:
            raise ValidationError("from_month must not be after to_month")

        rows, total = self._analytics_repo.get_monthly_volume(
            self._conn,
            symbol=resolved_symbol,
            from_month=from_month,
            to_month=to_month,
            limit=limit,
            offset=offset,
        )
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return MonthlyVolumeResponse(
            items=[
                MonthlyVolumeItem(
                    symbol_id=r.symbol_id,
                    symbol=r.symbol,
                    month_start=r.month_start,
                    avg_volume=r.avg_volume,
                    min_volume=r.min_volume,
                    max_volume=r.max_volume,
                    trading_days=r.trading_days,
                    prev_month_avg_volume=r.prev_month_avg_volume,
                    change_vs_prev_month=r.change_vs_prev_month,
                )
                for r in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
            as_of=as_of,
        )

    def get_best_worst_days(self, *, symbol: str | None = None) -> BestWorstDaysResponse:
        resolved_symbol = self._validate_optional_symbol(symbol)
        rows = self._analytics_repo.get_best_worst_days(self._conn, symbol=resolved_symbol)
        items = [
            BestWorstDayItem(
                symbol_id=r.symbol_id,
                symbol=r.symbol,
                trade_date=r.trade_date,
                daily_return=r.daily_return,
                best_rank=r.best_rank,
                worst_rank=r.worst_rank,
                bucket=r.bucket,
            )
            for r in rows
        ]
        best_days = sorted(
            [item for item in items if item.best_rank <= 5],
            key=lambda item: (item.symbol, item.best_rank, item.trade_date),
        )
        worst_days = sorted(
            [item for item in items if item.worst_rank <= 5],
            key=lambda item: (item.symbol, item.worst_rank, item.trade_date),
        )
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return BestWorstDaysResponse(
            symbol=resolved_symbol,
            items=items,
            best_days=best_days,
            worst_days=worst_days,
            as_of=as_of,
        )

    def get_volume_stats(self, *, symbol: str | None = None) -> VolumeStatsResponse:
        resolved_symbol = self._validate_optional_symbol(symbol)
        rows = self._analytics_repo.get_volume_stats(self._conn, symbol=resolved_symbol)
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return VolumeStatsResponse(
            items=[
                VolumeStatsItem(
                    symbol_id=r.symbol_id,
                    symbol=r.symbol,
                    avg_volume=r.avg_volume,
                    min_volume=r.min_volume,
                    max_volume=r.max_volume,
                    trading_days=r.trading_days,
                )
                for r in rows
            ],
            as_of=as_of,
        )

    def get_rolling_returns(
        self,
        *,
        symbol: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> RollingReturnsResponse:
        resolved_symbol = self._validate_optional_symbol(symbol)
        if start_date is not None and end_date is not None and start_date > end_date:
            raise ValidationError("start_date must not be after end_date")

        rows, total = self._analytics_repo.get_rolling_returns(
            self._conn,
            symbol=resolved_symbol,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            offset=offset,
        )
        as_of = self._system_repo.get_as_of_timestamp(self._conn)
        return RollingReturnsResponse(
            items=[
                RollingReturnItem(
                    symbol=r.symbol,
                    trade_date=r.trade_date,
                    close=r.close,
                    rolling_return_7d=r.rolling_return_7d,
                    rolling_return_30d=r.rolling_return_30d,
                )
                for r in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
            as_of=as_of,
        )
