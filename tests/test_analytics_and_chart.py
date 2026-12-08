from datetime import date
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import psycopg

from etl.analytics.charts import PriceSeriesRow, render_price_chart
from etl.analytics.reports import ANALYTICAL_QUERIES, SQL_DIR, fetch_quality_report


def test_analytical_sql_files_exist_and_avoid_raw_schema() -> None:
    for name, filename in ANALYTICAL_QUERIES.items():
        path = SQL_DIR / filename
        assert path.exists(), f"Missing SQL file for {name}: {path}"
        sql = path.read_text(encoding="utf-8")
        assert "raw." not in sql.lower(), f"{filename} must only query analytics schema"


def test_render_price_chart_png_html_and_empty_range(tmp_path: Path) -> None:
    assert render_price_chart([], symbol="AAPL", output_path=tmp_path / "empty.png") is None

    rows = [
        PriceSeriesRow(date(2024, 1, 2), 100.0, None, None, 1000, False),
        PriceSeriesRow(date(2024, 1, 3), 102.0, 101.0, None, 1200, False),
        PriceSeriesRow(date(2024, 1, 4), 105.0, 102.3, 102.3, 1500, True),
    ]
    png_path = render_price_chart(rows, symbol="AAPL", output_path=tmp_path / "aapl.png", include_volume=True)
    assert png_path is not None and png_path.exists()
    assert png_path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    html_path = render_price_chart(rows, symbol="AAPL", output_path=tmp_path / "aapl.html", chart_format="html", include_volume=True)
    assert html_path is not None and html_path.exists()
    html_text = html_path.read_text(encoding="utf-8")
    assert "<svg" in html_text
    assert "AAPL Price Chart" in html_text


class _ReportConn:
    def __init__(self, status: str | None, results: list[tuple[Any, ...]]) -> None:
        self._status = status
        self._results = results

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        is_status = "FROM ops.pipeline_runs" in sql
        status = self._status
        results = self._results

        class _Cur:
            def fetchone(self) -> Any:
                return (status,) if is_status else None

            def fetchall(self) -> list[tuple[Any, ...]]:
                return results

        return _Cur()


def test_fetch_quality_report_handles_skipped_and_non_pass() -> None:
    run_id = uuid4()
    skipped = fetch_quality_report(cast(psycopg.Connection[Any], _ReportConn("skipped", [])), run_id)
    assert skipped is not None
    assert skipped.quality_status == "skipped"
    assert skipped.non_pass_checks == []

    warn_report = fetch_quality_report(
        cast(psycopg.Connection[Any], _ReportConn("warn", [("null_required", "AAPL", "pass", 0, 0, 1, "ok"), ("missing_days", "AAPL", "warn", 0.02, 0.0, 0.05, "holiday")])),
        run_id,
    )
    assert warn_report is not None
    assert warn_report.pass_count == 1
    assert warn_report.warn_count == 1
    assert warn_report.fail_count == 0
    assert len(warn_report.non_pass_checks) == 1
    assert warn_report.non_pass_checks[0].check_name == "missing_days"
