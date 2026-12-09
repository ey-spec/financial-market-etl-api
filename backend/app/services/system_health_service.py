from __future__ import annotations

from datetime import UTC, datetime

from app.core.config import BackendSettings
from app.core.database import DatabaseManager
from app.core.exceptions import DatabaseUnavailableError
from app.repositories.pipeline_runs_repository import PipelineRunsRepository
from app.repositories.prices_repository import PricesRepository
from app.repositories.symbols_repository import SymbolsRepository
from app.repositories.system_repository import SystemRepository
from app.schemas.system import (
    ApiUsageItem,
    HealthResponse,
    ReadyResponse,
    SymbolWatermarkItem,
    SystemStatusResponse,
)


class SystemHealthService:
    """Service for API liveness, database readiness, and operational system telemetry."""

    def __init__(
        self,
        *,
        db_manager: DatabaseManager,
        system_repo: SystemRepository,
        runs_repo: PipelineRunsRepository,
        prices_repo: PricesRepository,
        settings: BackendSettings,
        symbols_repo: SymbolsRepository | None = None,
    ) -> None:
        self._db_manager = db_manager
        self._system_repo = system_repo
        self._runs_repo = runs_repo
        self._prices_repo = prices_repo
        self._symbols_repo = symbols_repo or SymbolsRepository()
        self._settings = settings

    def get_liveness(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=self._settings.api_title,
            version=self._settings.api_version,
            timestamp=datetime.now(UTC),
        )

    def get_readiness(self) -> ReadyResponse:
        connected = self._db_manager.check_health()
        if not connected:
            raise DatabaseUnavailableError("PostgreSQL database is unreachable")

        as_of = None
        for conn in self._db_manager.get_connection():
            as_of = self._system_repo.get_as_of_timestamp(conn)
            break

        return ReadyResponse(
            status="ready",
            database="connected",
            as_of=as_of,
            timestamp=datetime.now(UTC),
        )

    def get_system_status(self) -> SystemStatusResponse:
        connected = self._db_manager.check_health()
        checked_at = datetime.now(UTC)
        if not connected:
            return SystemStatusResponse(
                api_status="ok",
                database_connected=False,
                database_readiness="unavailable",
                total_active_symbols=0,
                total_historical_records=0,
                checked_at=checked_at,
            )

        for conn in self._db_manager.get_connection():
            latest_success = self._runs_repo.get_latest_successful_run(conn)
            price_stats = self._prices_repo.get_overview_stats(conn)
            active_symbols = self._symbols_repo.count_active_symbols(conn)
            api_usage = self._system_repo.get_api_usage(conn, limit=30)
            watermarks = self._system_repo.get_watermarks(conn)
            return SystemStatusResponse(
                api_status="ok",
                database_connected=True,
                database_readiness="ready",
                latest_successful_run_id=latest_success.run_id if latest_success else None,
                latest_successful_run_ended_at=latest_success.ended_at if latest_success else None,
                latest_successful_run_quality_status=latest_success.quality_status if latest_success else None,
                latest_trading_date=price_stats.latest_trading_date,
                latest_final_trading_date=price_stats.latest_final_trading_date,
                total_active_symbols=active_symbols,
                total_historical_records=price_stats.total_records,
                api_usage=[
                    ApiUsageItem(
                        provider=u.provider,
                        usage_date=u.usage_date,
                        credits_used=u.credits_used,
                        updated_at=u.updated_at,
                    )
                    for u in api_usage
                ],
                watermarks=[
                    SymbolWatermarkItem(
                        symbol=w.symbol,
                        exchange=w.exchange,
                        primary_provider=w.primary_provider,
                        last_loaded_date=w.last_loaded_date,
                        run_id=w.run_id,
                        updated_at=w.updated_at,
                    )
                    for w in watermarks
                ],
                checked_at=checked_at,
            )

        return SystemStatusResponse(
            api_status="ok",
            database_connected=False,
            database_readiness="unavailable",
            total_active_symbols=0,
            total_historical_records=0,
            checked_at=checked_at,
        )
