from __future__ import annotations

from typing import Any

import psycopg

from app.core.config import BackendSettings
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.data_quality_repository import DataQualityRepository
from app.repositories.pipeline_runs_repository import PipelineRunsRepository
from app.repositories.prices_repository import PricesRepository
from app.repositories.symbols_repository import SymbolsRepository
from app.repositories.system_repository import SystemRepository
from app.schemas.overview import OverviewKPIs, OverviewResponse
from app.services._mappers import (
    to_daily_price_item,
    to_pipeline_run_item,
    to_top_mover_item,
)


class MarketOverviewService:
    """Orchestrates Market Overview KPIs, top movers, latest records, and pipeline summary."""

    def __init__(
        self,
        *,
        conn: psycopg.Connection[Any],
        symbols_repo: SymbolsRepository,
        prices_repo: PricesRepository,
        analytics_repo: AnalyticsRepository,
        runs_repo: PipelineRunsRepository,
        quality_repo: DataQualityRepository,
        system_repo: SystemRepository,
        settings: BackendSettings,
    ) -> None:
        self._conn = conn
        self._symbols_repo = symbols_repo
        self._prices_repo = prices_repo
        self._analytics_repo = analytics_repo
        self._runs_repo = runs_repo
        self._quality_repo = quality_repo
        self._system_repo = system_repo
        self._settings = settings

    def get_overview(
        self,
        *,
        movers_limit: int = 5,
        records_limit: int = 15,
        records_offset: int = 0,
        records_sort_by: str = "trade_date",
        records_sort_order: str = "desc",
        include_preliminary: bool = True,
    ) -> OverviewResponse:
        active_symbols = self._symbols_repo.count_active_symbols(self._conn)
        price_stats = self._prices_repo.get_overview_stats(self._conn)
        latest_run = self._runs_repo.get_latest_run(self._conn)
        as_of = self._system_repo.get_as_of_timestamp(self._conn)

        # Determine overall quality status without falsely marking unavailable checks as passed
        quality_status = "unavailable"
        if latest_run is not None and latest_run.quality_status is not None:
            quality_status = latest_run.quality_status
        else:
            history = self._quality_repo.get_quality_history(self._conn, limit=5)
            for item in history:
                if item.quality_status is not None:
                    quality_status = item.quality_status
                    break

        movers = self._analytics_repo.get_top_movers(self._conn)
        top_gainers = [
            to_top_mover_item(r)
            for r in sorted(movers, key=lambda item: (item.gainer_rank, item.symbol))[:movers_limit]
        ]
        top_losers = [
            to_top_mover_item(r)
            for r in sorted(movers, key=lambda item: (item.loser_rank, item.symbol))[:movers_limit]
        ]

        latest_rows, latest_total = self._prices_repo.query_market_data(
            self._conn,
            include_preliminary=include_preliminary,
            sort_by=records_sort_by,
            sort_order=records_sort_order,
            limit=records_limit,
            offset=records_offset,
        )

        latest_run_item = to_pipeline_run_item(latest_run) if latest_run is not None else None
        kpis = OverviewKPIs(
            total_active_symbols=active_symbols,
            total_historical_records=price_stats.total_records,
            latest_trading_date=price_stats.latest_trading_date,
            latest_final_trading_date=price_stats.latest_final_trading_date,
            latest_pipeline_run=latest_run_item,
            total_rows_loaded_latest_run=latest_run.rows_loaded if latest_run is not None else 0,
            overall_data_quality_status=quality_status,
        )

        return OverviewResponse(
            kpis=kpis,
            top_gainers=top_gainers,
            top_losers=top_losers,
            latest_records=[to_daily_price_item(r) for r in latest_rows],
            latest_records_total=latest_total,
            as_of=as_of,
        )
