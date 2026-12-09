from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.config import BackendSettings
from app.core.database import DatabaseManager
from app.core.dependencies import (
    get_analytics_repo,
    get_data_quality_repo,
    get_db_connection,
    get_pipeline_runs_repo,
    get_prices_repo,
    get_symbols_repo,
    get_system_repo,
)
from app.main import create_app
from app.models.analytics import (
    BestWorstDayRecord,
    MonthlyVolumeRecord,
    RollingReturnRecord,
    SymbolVolumeStatsRecord,
    TopMoverRecord,
)
from app.models.market_data import DailyPriceRecord, NormalizedPricePoint, OverviewPriceStats
from app.models.pipeline import PipelineRunRecord, PipelineRunSymbolRecord
from app.models.quality import ApiUsageRecord, QualityCheckRecord, QualityRunSummaryRecord, SymbolWatermarkRecord
from app.models.symbol import SymbolRecord

SAMPLE_RUN_ID = UUID("11111111-1111-1111-1111-111111111111")
NOW = datetime(2026, 4, 15, 22, 10, 0, tzinfo=UTC)


class FakeSymbolsRepo:
    def __init__(self) -> None:
        self.symbols = [
            SymbolRecord(
                symbol_id=1,
                symbol="AAPL",
                name="Apple Inc.",
                exchange="NASDAQ",
                mic_code="XNAS",
                currency="USD",
                exchange_timezone="America/New_York",
                instrument_type="Common Stock",
                primary_provider="twelvedata",
                is_active=True,
                created_at=NOW,
                updated_at=NOW,
                latest_trade_date=date(2026, 4, 15),
                last_loaded_date=date(2026, 4, 15),
            ),
            SymbolRecord(
                symbol_id=2,
                symbol="MSFT",
                name="Microsoft Corp.",
                exchange="NASDAQ",
                mic_code="XNAS",
                currency="USD",
                exchange_timezone="America/New_York",
                instrument_type="Common Stock",
                primary_provider="twelvedata",
                is_active=True,
                created_at=NOW,
                updated_at=NOW,
                latest_trade_date=date(2026, 4, 15),
                last_loaded_date=date(2026, 4, 15),
            ),
        ]

    def list_symbols(self, conn: Any, *, exchange=None, is_active=None, search=None, limit=100, offset=0):
        items = self.symbols
        if exchange:
            items = [s for s in items if s.exchange.upper() == exchange.upper()]
        if is_active is not None:
            items = [s for s in items if s.is_active == is_active]
        if search:
            q = search.lower()
            items = [s for s in items if q in s.symbol.lower() or (s.name and q in s.name.lower())]
        return items[offset : offset + limit], len(items)

    def get_symbol(self, conn: Any, symbol: str):
        for s in self.symbols:
            if s.symbol.upper() == symbol.strip().upper():
                return s
        return None

    def list_exchanges(self, conn: Any):
        return sorted({s.exchange for s in self.symbols})

    def count_active_symbols(self, conn: Any):
        return sum(1 for s in self.symbols if s.is_active)


class FakePricesRepo:
    def __init__(self) -> None:
        self.rows = [
            DailyPriceRecord(
                symbol="AAPL",
                exchange="NASDAQ",
                currency="USD",
                trade_date=date(2026, 4, 14),
                open=200.0,
                high=205.0,
                low=199.0,
                close=200.0,
                adjusted_close=200.0,
                volume=50_000_000,
                daily_return=0.01,
                cumulative_return=0.10,
                ma_short=198.0,
                ma_long=195.0,
                vol_avg_short=45_000_000.0,
                vol_avg_long=44_000_000.0,
                volatility_long=0.015,
                rolling_high_long=205.0,
                rolling_low_long=185.0,
                has_missing_values=False,
                is_preliminary=False,
            ),
            DailyPriceRecord(
                symbol="AAPL",
                exchange="NASDAQ",
                currency="USD",
                trade_date=date(2026, 4, 15),
                open=202.0,
                high=212.0,
                low=201.0,
                close=210.0,
                adjusted_close=210.0,
                volume=60_000_000,
                daily_return=0.05,
                cumulative_return=0.155,
                ma_short=200.0,
                ma_long=196.0,
                vol_avg_short=47_000_000.0,
                vol_avg_long=45_000_000.0,
                volatility_long=0.016,
                rolling_high_long=212.0,
                rolling_low_long=185.0,
                has_missing_values=False,
                is_preliminary=True,
            ),
            DailyPriceRecord(
                symbol="MSFT",
                exchange="NASDAQ",
                currency="USD",
                trade_date=date(2026, 4, 14),
                open=400.0,
                high=404.0,
                low=398.0,
                close=400.0,
                adjusted_close=400.0,
                volume=22_000_000,
                daily_return=-0.01,
                cumulative_return=0.04,
                ma_short=402.0,
                ma_long=399.0,
                vol_avg_short=21_000_000.0,
                vol_avg_long=20_000_000.0,
                volatility_long=0.012,
                rolling_high_long=410.0,
                rolling_low_long=385.0,
                has_missing_values=False,
                is_preliminary=False,
            ),
        ]

    def get_symbol_prices(
        self,
        conn: Any,
        *,
        symbol,
        start_date,
        end_date,
        include_preliminary=False,
        sort_order="asc",
        limit=1000,
        offset=0,
    ):
        filtered = [
            r
            for r in self.rows
            if r.symbol.upper() == symbol.upper()
            and start_date <= r.trade_date <= end_date
            and (include_preliminary or not r.is_preliminary)
        ]
        filtered.sort(key=lambda r: r.trade_date, reverse=(sort_order == "desc"))
        return filtered[offset : offset + limit], len(filtered)

    def query_market_data(
        self,
        conn: Any,
        *,
        symbols=None,
        exchange=None,
        search=None,
        start_date=None,
        end_date=None,
        include_preliminary=False,
        sort_by="trade_date",
        sort_order="desc",
        limit=50,
        offset=0,
    ):
        filtered = list(self.rows)
        if symbols:
            up = {s.upper() for s in symbols}
            filtered = [r for r in filtered if r.symbol.upper() in up]
        if exchange:
            filtered = [r for r in filtered if r.exchange.upper() == exchange.upper()]
        if search:
            filtered = [r for r in filtered if search.lower() in r.symbol.lower()]
        if start_date:
            filtered = [r for r in filtered if r.trade_date >= start_date]
        if end_date:
            filtered = [r for r in filtered if r.trade_date <= end_date]
        if not include_preliminary:
            filtered = [r for r in filtered if not r.is_preliminary]
        filtered.sort(
            key=lambda r: getattr(r, sort_by) if getattr(r, sort_by) is not None else 0,
            reverse=(sort_order == "desc"),
        )
        return filtered[offset : offset + limit], len(filtered)

    def get_overview_stats(self, conn: Any):
        return OverviewPriceStats(
            total_records=len(self.rows),
            latest_trading_date=date(2026, 4, 15),
            latest_final_trading_date=date(2026, 4, 14),
        )

    def get_multi_symbol_closes(self, conn: Any, *, symbols, start_date, end_date, include_preliminary=False):
        up = {s.upper() for s in symbols}
        return [
            NormalizedPricePoint(
                symbol=r.symbol,
                trade_date=r.trade_date,
                close=r.close,
                is_preliminary=r.is_preliminary,
            )
            for r in self.rows
            if r.symbol.upper() in up
            and start_date <= r.trade_date <= end_date
            and (include_preliminary or not r.is_preliminary)
        ]


class FakeAnalyticsRepo:
    def get_top_movers(self, conn: Any):
        return [
            TopMoverRecord(
                symbol_id=1,
                symbol="AAPL",
                name="Apple Inc.",
                exchange="NASDAQ",
                currency="USD",
                period_start=date(2026, 3, 16),
                period_end=date(2026, 4, 14),
                start_close=180.0,
                end_close=200.0,
                period_return=0.11111111,
                rows_in_period=21,
                gainer_rank=1,
                loser_rank=2,
            ),
            TopMoverRecord(
                symbol_id=2,
                symbol="MSFT",
                name="Microsoft Corp.",
                exchange="NASDAQ",
                currency="USD",
                period_start=date(2026, 3, 16),
                period_end=date(2026, 4, 14),
                start_close=410.0,
                end_close=400.0,
                period_return=-0.02439024,
                rows_in_period=21,
                gainer_rank=2,
                loser_rank=1,
            ),
        ]

    def get_monthly_volume(self, conn: Any, *, symbol=None, from_month=None, to_month=None, limit=100, offset=0):
        items = [
            MonthlyVolumeRecord(
                symbol_id=1,
                symbol="AAPL",
                month_start=date(2026, 4, 1),
                avg_volume=50_000_000.0,
                min_volume=40_000_000,
                max_volume=60_000_000,
                trading_days=10,
                prev_month_avg_volume=45_000_000.0,
                change_vs_prev_month=0.11111111,
            )
        ]
        if symbol:
            items = [i for i in items if i.symbol.upper() == symbol.upper()]
        return items[offset : offset + limit], len(items)

    def get_best_worst_days(self, conn: Any, *, symbol=None):
        items = [
            BestWorstDayRecord(
                symbol_id=1,
                symbol="AAPL",
                trade_date=date(2026, 4, 14),
                daily_return=0.05,
                best_rank=1,
                worst_rank=20,
                bucket="best",
            ),
            BestWorstDayRecord(
                symbol_id=1,
                symbol="AAPL",
                trade_date=date(2026, 4, 2),
                daily_return=-0.03,
                best_rank=20,
                worst_rank=1,
                bucket="worst",
            ),
        ]
        if symbol:
            items = [i for i in items if i.symbol.upper() == symbol.upper()]
        return items

    def get_volume_stats(self, conn: Any, *, symbol=None):
        items = [
            SymbolVolumeStatsRecord(
                symbol_id=1,
                symbol="AAPL",
                avg_volume=48_000_000.0,
                min_volume=35_000_000,
                max_volume=70_000_000,
                trading_days=250,
            )
        ]
        if symbol:
            items = [i for i in items if i.symbol.upper() == symbol.upper()]
        return items

    def get_rolling_returns(self, conn: Any, *, symbol=None, start_date=None, end_date=None, limit=200, offset=0):
        items = [
            RollingReturnRecord(
                symbol="AAPL",
                trade_date=date(2026, 4, 14),
                close=200.0,
                rolling_return_7d=0.04,
                rolling_return_30d=0.11,
            )
        ]
        if symbol:
            items = [i for i in items if i.symbol.upper() == symbol.upper()]
        return items[offset : offset + limit], len(items)


class FakeRunsRepo:
    def __init__(self) -> None:
        self.runs = [
            PipelineRunRecord(
                run_id=SAMPLE_RUN_ID,
                airflow_dag_id="market_data_pipeline",
                airflow_run_id="manual__2026-04-15",
                trigger_type="scheduled",
                mode="incremental",
                status="success",
                quality_status="pass",
                params={"symbols": ["AAPL", "MSFT"]},
                started_at=NOW,
                ended_at=NOW,
                created_at=NOW,
                symbols_requested=2,
                symbols_succeeded=2,
                symbols_no_new_data=0,
                symbols_failed=0,
                symbols_quarantined=0,
                symbols_deferred=0,
                rows_extracted=4,
                rows_rejected=0,
                duplicates_removed=0,
                rows_inserted=3,
                rows_updated=1,
                rows_unchanged=0,
                rows_loaded=4,
                rows_recalculated=0,
                error_type=None,
                error_message=None,
            )
        ]
        self.symbols = [
            PipelineRunSymbolRecord(
                run_id=SAMPLE_RUN_ID,
                symbol="AAPL",
                provider="twelvedata",
                batch_no=1,
                status="success",
                rows_extracted=2,
                rows_rejected=0,
                duplicates_removed=0,
                rows_inserted=2,
                rows_updated=0,
                rows_unchanged=0,
                rows_loaded=2,
                rows_recalculated=0,
                error_type=None,
                error_message=None,
                started_at=NOW,
                ended_at=NOW,
                updated_at=NOW,
            )
        ]

    def list_runs(self, conn: Any, **kwargs):
        return self.runs, len(self.runs)

    def get_run(self, conn: Any, run_id: UUID):
        return next((r for r in self.runs if r.run_id == run_id), None)

    def get_latest_run(self, conn: Any):
        return self.runs[0]

    def get_latest_successful_run(self, conn: Any):
        return self.runs[0]

    def get_run_symbols(self, conn: Any, run_id: UUID, *, status=None):
        items = [s for s in self.symbols if s.run_id == run_id]
        if status:
            items = [s for s in items if s.status == status]
        return items


class FakeQualityRepo:
    def __init__(self) -> None:
        self.checks = [
            QualityCheckRecord(
                result_id=1,
                run_id=SAMPLE_RUN_ID,
                check_name="null_required",
                symbol="AAPL",
                status="pass",
                measured_value=0.0,
                warn_threshold=0.0,
                fail_threshold=1.0,
                message="AAPL: rows with a null required column",
                checked_at=NOW,
            ),
            QualityCheckRecord(
                result_id=2,
                run_id=SAMPLE_RUN_ID,
                check_name="missing_days",
                symbol="AAPL",
                status="warn",
                measured_value=0.02,
                warn_threshold=0.0,
                fail_threshold=0.05,
                message="AAPL: 1 of 50 expected trading days missing",
                checked_at=NOW,
            ),
        ]

    def get_run_checks(self, conn: Any, run_id: UUID):
        return [c for c in self.checks if c.run_id == run_id]

    def list_checks(self, conn: Any, *, run_id=None, symbol=None, status=None, check_name=None, limit=100, offset=0):
        items = list(self.checks)
        if run_id:
            items = [c for c in items if c.run_id == run_id]
        if symbol:
            items = [c for c in items if c.symbol and c.symbol.upper() == symbol.upper()]
        if status:
            items = [c for c in items if c.status == status]
        if check_name:
            items = [c for c in items if c.check_name == check_name]
        return items[offset : offset + limit], len(items)

    def get_quality_history(self, conn: Any, *, limit=25):
        return [
            QualityRunSummaryRecord(
                run_id=SAMPLE_RUN_ID,
                mode="incremental",
                trigger_type="scheduled",
                run_status="success",
                quality_status="warn",
                started_at=NOW,
                ended_at=NOW,
                pass_count=1,
                warn_count=1,
                fail_count=0,
                total_checks=2,
            )
        ]

    def list_distinct_check_names(self, conn: Any):
        return ["missing_days", "null_required"]


class FakeSystemRepo:
    def get_as_of_timestamp(self, conn: Any):
        return NOW

    def get_api_usage(self, conn: Any, *, limit=30):
        return [
            ApiUsageRecord(
                provider="twelvedata",
                usage_date=date(2026, 4, 15),
                credits_used=12,
                updated_at=NOW,
            )
        ]

    def get_watermarks(self, conn: Any):
        return [
            SymbolWatermarkRecord(
                symbol="AAPL",
                exchange="NASDAQ",
                primary_provider="twelvedata",
                last_loaded_date=date(2026, 4, 14),
                run_id=SAMPLE_RUN_ID,
                updated_at=NOW,
            )
        ]


class FakeDbManager(DatabaseManager):
    def __init__(self, *, healthy: bool = True) -> None:
        super().__init__(BackendSettings())
        self.healthy = healthy

    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def check_health(self) -> bool:
        return self.healthy

    def get_connection(self):
        yield object()


@pytest.fixture()
def api_client() -> TestClient:
    settings = BackendSettings()
    db_manager = FakeDbManager(healthy=True)
    app = create_app(settings=settings, db_manager=db_manager)

    symbols_repo = FakeSymbolsRepo()
    prices_repo = FakePricesRepo()
    analytics_repo = FakeAnalyticsRepo()
    runs_repo = FakeRunsRepo()
    quality_repo = FakeQualityRepo()
    system_repo = FakeSystemRepo()

    app.dependency_overrides[get_db_connection] = lambda: object()
    app.dependency_overrides[get_symbols_repo] = lambda: symbols_repo
    app.dependency_overrides[get_prices_repo] = lambda: prices_repo
    app.dependency_overrides[get_analytics_repo] = lambda: analytics_repo
    app.dependency_overrides[get_pipeline_runs_repo] = lambda: runs_repo
    app.dependency_overrides[get_data_quality_repo] = lambda: quality_repo
    app.dependency_overrides[get_system_repo] = lambda: system_repo

    return TestClient(app)


def test_uuid_constant_valid() -> None:
    assert str(SAMPLE_RUN_ID) == "11111111-1111-1111-1111-111111111111"
