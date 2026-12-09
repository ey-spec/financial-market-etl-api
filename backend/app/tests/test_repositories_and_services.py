from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest

from app.core.exceptions import ValidationError
from app.models.pipeline import PipelineRunRecord
from app.repositories.prices_repository import PricesRepository
from app.services.data_quality_service import DataQualityService
from app.services.market_data_service import _csv_safe
from app.services.pipeline_monitoring_service import PipelineMonitoringService


class _RecordingCursor:
    def __init__(self, row_value: Any = (0,)) -> None:
        self.executed: list[tuple[str, Any]] = []
        self._row_value = row_value

    def execute(self, sql: str, params: Any = None) -> _RecordingCursor:
        self.executed.append((sql, params))
        return self

    def fetchone(self) -> Any:
        return self._row_value

    def fetchall(self) -> list[Any]:
        return []


def test_prices_repository_rejects_arbitrary_sort_column() -> None:
    conn = _RecordingCursor((0,))
    repo = PricesRepository()
    rows, total = repo.query_market_data(
        conn,  # type: ignore[arg-type]
        symbols=["AAPL"],
        sort_by="malicious; DROP TABLE fact_daily_prices;",
        sort_order="asc",
    )
    assert rows == []
    assert total == 0
    data_sql, params = conn.executed[1]
    assert "ORDER BY f.trade_date ASC" in data_sql
    assert "DROP TABLE" not in data_sql
    assert params[0] == ["AAPL"]


def test_unavailable_quality_never_marked_as_passed() -> None:
    run_id = UUID("22222222-2222-2222-2222-222222222222")
    now = datetime(2026, 4, 15, 10, 0, tzinfo=UTC)

    class _RunRepo:
        def get_run(self, conn: Any, rid: UUID) -> PipelineRunRecord:
            return PipelineRunRecord(
                run_id=rid,
                airflow_dag_id=None,
                airflow_run_id=None,
                trigger_type="manual",
                mode="incremental",
                status="success",
                quality_status="pass",
                params={},
                started_at=now,
                ended_at=now,
                created_at=now,
                symbols_requested=1,
                symbols_succeeded=1,
                symbols_no_new_data=0,
                symbols_failed=0,
                symbols_quarantined=0,
                symbols_deferred=0,
                rows_extracted=1,
                rows_rejected=0,
                duplicates_removed=0,
                rows_inserted=1,
                rows_updated=0,
                rows_unchanged=0,
                rows_loaded=1,
                rows_recalculated=0,
                error_type=None,
                error_message=None,
            )

    class _EmptyQualityRepo:
        def get_run_checks(self, conn: Any, rid: UUID) -> list[Any]:
            return []

    svc = DataQualityService(
        conn=object(),  # type: ignore[arg-type]
        runs_repo=_RunRepo(),  # type: ignore[arg-type]
        quality_repo=_EmptyQualityRepo(),  # type: ignore[arg-type]
    )
    report = svc.get_run_quality(run_id)
    assert report.quality_status == "unavailable"
    assert report.pass_count == 0


def test_pipeline_monitoring_filter_validation() -> None:
    svc = PipelineMonitoringService(
        conn=object(),  # type: ignore[arg-type]
        runs_repo=object(),  # type: ignore[arg-type]
        quality_repo=object(),  # type: ignore[arg-type]
    )
    with pytest.raises(ValidationError):
        svc.list_runs(status="bogus")
    with pytest.raises(ValidationError):
        svc.list_runs(mode="invalid")


def test_csv_formula_neutralization() -> None:
    assert _csv_safe("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert _csv_safe("+1+1") == "'+1+1"
    assert _csv_safe("AAPL") == "AAPL"
    assert _csv_safe(None) == ""
