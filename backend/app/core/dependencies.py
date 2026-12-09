from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache
from typing import Any

import psycopg
from fastapi import Depends, Request

from app.core.config import BackendSettings
from app.core.database import DatabaseManager
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.data_quality_repository import DataQualityRepository
from app.repositories.pipeline_runs_repository import PipelineRunsRepository
from app.repositories.prices_repository import PricesRepository
from app.repositories.symbols_repository import SymbolsRepository
from app.repositories.system_repository import SystemRepository
from app.services.analytics_service import FinancialAnalyticsService
from app.services.data_quality_service import DataQualityService
from app.services.market_data_service import MarketDataService
from app.services.overview_service import MarketOverviewService
from app.services.pipeline_monitoring_service import PipelineMonitoringService
from app.services.symbols_service import SymbolService
from app.services.system_health_service import SystemHealthService


@lru_cache(maxsize=1)
def get_settings() -> BackendSettings:
    return BackendSettings()


def get_db_manager(request: Request) -> DatabaseManager:
    return request.app.state.db_manager  # type: ignore[no-any-return]


def get_db_connection(
    db_manager: DatabaseManager = Depends(get_db_manager),
) -> Generator[psycopg.Connection[Any], None, None]:
    yield from db_manager.get_connection()


# Repository providers
def get_symbols_repo() -> SymbolsRepository:
    return SymbolsRepository()


def get_prices_repo() -> PricesRepository:
    return PricesRepository()


def get_analytics_repo() -> AnalyticsRepository:
    return AnalyticsRepository()


def get_pipeline_runs_repo() -> PipelineRunsRepository:
    return PipelineRunsRepository()


def get_data_quality_repo() -> DataQualityRepository:
    return DataQualityRepository()


def get_system_repo() -> SystemRepository:
    return SystemRepository()


# Service providers
def get_overview_service(
    conn: psycopg.Connection[Any] = Depends(get_db_connection),
    symbols_repo: SymbolsRepository = Depends(get_symbols_repo),
    prices_repo: PricesRepository = Depends(get_prices_repo),
    analytics_repo: AnalyticsRepository = Depends(get_analytics_repo),
    runs_repo: PipelineRunsRepository = Depends(get_pipeline_runs_repo),
    quality_repo: DataQualityRepository = Depends(get_data_quality_repo),
    system_repo: SystemRepository = Depends(get_system_repo),
    settings: BackendSettings = Depends(get_settings),
) -> MarketOverviewService:
    return MarketOverviewService(
        conn=conn,
        symbols_repo=symbols_repo,
        prices_repo=prices_repo,
        analytics_repo=analytics_repo,
        runs_repo=runs_repo,
        quality_repo=quality_repo,
        system_repo=system_repo,
        settings=settings,
    )


def get_symbol_service(
    conn: psycopg.Connection[Any] = Depends(get_db_connection),
    symbols_repo: SymbolsRepository = Depends(get_symbols_repo),
    system_repo: SystemRepository = Depends(get_system_repo),
) -> SymbolService:
    return SymbolService(conn=conn, symbols_repo=symbols_repo, system_repo=system_repo)


def get_market_data_service(
    conn: psycopg.Connection[Any] = Depends(get_db_connection),
    symbols_repo: SymbolsRepository = Depends(get_symbols_repo),
    prices_repo: PricesRepository = Depends(get_prices_repo),
    system_repo: SystemRepository = Depends(get_system_repo),
    settings: BackendSettings = Depends(get_settings),
) -> MarketDataService:
    return MarketDataService(
        conn=conn,
        symbols_repo=symbols_repo,
        prices_repo=prices_repo,
        system_repo=system_repo,
        settings=settings,
    )


def get_analytics_service(
    conn: psycopg.Connection[Any] = Depends(get_db_connection),
    symbols_repo: SymbolsRepository = Depends(get_symbols_repo),
    analytics_repo: AnalyticsRepository = Depends(get_analytics_repo),
    system_repo: SystemRepository = Depends(get_system_repo),
) -> FinancialAnalyticsService:
    return FinancialAnalyticsService(
        conn=conn,
        symbols_repo=symbols_repo,
        analytics_repo=analytics_repo,
        system_repo=system_repo,
    )


def get_pipeline_monitoring_service(
    conn: psycopg.Connection[Any] = Depends(get_db_connection),
    runs_repo: PipelineRunsRepository = Depends(get_pipeline_runs_repo),
    quality_repo: DataQualityRepository = Depends(get_data_quality_repo),
) -> PipelineMonitoringService:
    return PipelineMonitoringService(conn=conn, runs_repo=runs_repo, quality_repo=quality_repo)


def get_data_quality_service(
    conn: psycopg.Connection[Any] = Depends(get_db_connection),
    runs_repo: PipelineRunsRepository = Depends(get_pipeline_runs_repo),
    quality_repo: DataQualityRepository = Depends(get_data_quality_repo),
) -> DataQualityService:
    return DataQualityService(conn=conn, runs_repo=runs_repo, quality_repo=quality_repo)


def get_system_health_service(
    db_manager: DatabaseManager = Depends(get_db_manager),
    system_repo: SystemRepository = Depends(get_system_repo),
    runs_repo: PipelineRunsRepository = Depends(get_pipeline_runs_repo),
    prices_repo: PricesRepository = Depends(get_prices_repo),
    symbols_repo: SymbolsRepository = Depends(get_symbols_repo),
    settings: BackendSettings = Depends(get_settings),
) -> SystemHealthService:
    return SystemHealthService(
        db_manager=db_manager,
        system_repo=system_repo,
        runs_repo=runs_repo,
        prices_repo=prices_repo,
        symbols_repo=symbols_repo,
        settings=settings,
    )
