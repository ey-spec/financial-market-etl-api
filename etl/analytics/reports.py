from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg

SQL_DIR = Path(__file__).resolve().parent.parent.parent / "sql"

ANALYTICAL_QUERIES: dict[str, str] = {
    "top_gainers_losers": "01_top_gainers_losers.sql",
    "monthly_avg_volume": "02_monthly_avg_volume.sql",
    "rolling_returns": "03_rolling_returns.sql",
    "best_worst_days": "04_best_worst_days.sql",
    "moving_average_crosscheck": "05_moving_average_crosscheck.sql",
}

RUN_HISTORY_SQL = """
SELECT run_id,
       trigger_type,
       mode,
       status,
       quality_status,
       started_at,
       ended_at,
       symbols_requested,
       symbols_succeeded,
       symbols_no_new_data,
       symbols_failed,
       symbols_quarantined,
       symbols_deferred,
       rows_extracted,
       rows_loaded,
       rows_rejected,
       error_type,
       error_message
FROM ops.pipeline_runs
ORDER BY created_at DESC
LIMIT %s
"""

RUN_HEADER_SQL = """
SELECT run_id,
       trigger_type,
       mode,
       status,
       quality_status,
       started_at,
       ended_at,
       symbols_requested,
       symbols_succeeded,
       symbols_no_new_data,
       symbols_failed,
       symbols_quarantined,
       symbols_deferred,
       rows_extracted,
       rows_loaded,
       rows_rejected,
       duplicates_removed,
       rows_inserted,
       rows_updated,
       rows_unchanged,
       rows_recalculated,
       error_type,
       error_message
FROM ops.pipeline_runs
WHERE run_id = %s
"""

RUN_SYMBOLS_SQL = """
SELECT symbol,
       provider,
       batch_no,
       status,
       rows_extracted,
       rows_rejected,
       duplicates_removed,
       rows_inserted,
       rows_updated,
       rows_unchanged,
       rows_loaded,
       rows_recalculated,
       error_type,
       error_message
FROM ops.pipeline_run_symbols
WHERE run_id = %s
ORDER BY batch_no, symbol
"""

QUALITY_RUN_STATUS_SQL = "SELECT quality_status FROM ops.pipeline_runs WHERE run_id = %s"

QUALITY_RESULTS_SQL = """
SELECT qr.check_name,
       s.symbol,
       qr.status,
       qr.measured_value,
       qr.warn_threshold,
       qr.fail_threshold,
       qr.message
FROM ops.quality_results qr
LEFT JOIN analytics.dim_symbol s ON s.symbol_id = qr.symbol_id
WHERE qr.run_id = %s
ORDER BY qr.status DESC, qr.check_name, s.symbol
"""


@dataclass(frozen=True)
class RunSummary:
    run_id: UUID
    trigger_type: str
    mode: str
    status: str
    quality_status: str | None
    started_at: datetime | None
    ended_at: datetime | None
    symbols_requested: int
    symbols_succeeded: int
    symbols_no_new_data: int
    symbols_failed: int
    symbols_quarantined: int
    symbols_deferred: int
    rows_extracted: int
    rows_loaded: int
    rows_rejected: int
    error_type: str | None
    error_message: str | None


@dataclass(frozen=True)
class SymbolRunDetail:
    symbol: str
    provider: str
    batch_no: int | None
    status: str
    rows_extracted: int
    rows_rejected: int
    duplicates_removed: int
    rows_inserted: int
    rows_updated: int
    rows_unchanged: int
    rows_loaded: int
    rows_recalculated: int
    error_type: str | None
    error_message: str | None


@dataclass(frozen=True)
class RunDetails:
    run: RunSummary
    symbols: list[SymbolRunDetail]


@dataclass(frozen=True)
class QualityCheckDetail:
    check_name: str
    symbol: str | None
    status: str
    measured_value: float | None
    warn_threshold: float | None
    fail_threshold: float | None
    message: str | None


@dataclass(frozen=True)
class QualityReport:
    run_id: UUID
    quality_status: str | None
    pass_count: int
    warn_count: int
    fail_count: int
    non_pass_checks: list[QualityCheckDetail]


def fetch_run_history(conn: psycopg.Connection[Any], *, limit: int = 20) -> list[RunSummary]:
    """UC-13: Fetch recent pipeline runs from ops.pipeline_runs."""
    rows = conn.execute(RUN_HISTORY_SQL, (limit,)).fetchall()
    return [
        RunSummary(
            run_id=r[0] if isinstance(r[0], UUID) else UUID(str(r[0])),
            trigger_type=str(r[1]),
            mode=str(r[2]),
            status=str(r[3]),
            quality_status=str(r[4]) if r[4] is not None else None,
            started_at=r[5],
            ended_at=r[6],
            symbols_requested=int(r[7]),
            symbols_succeeded=int(r[8]),
            symbols_no_new_data=int(r[9]),
            symbols_failed=int(r[10]),
            symbols_quarantined=int(r[11]),
            symbols_deferred=int(r[12]),
            rows_extracted=int(r[13]),
            rows_loaded=int(r[14]),
            rows_rejected=int(r[15]),
            error_type=str(r[16]) if r[16] is not None else None,
            error_message=str(r[17]) if r[17] is not None else None,
        )
        for r in rows
    ]


def fetch_run_details(conn: psycopg.Connection[Any], run_id: UUID) -> RunDetails | None:
    """UC-13: Fetch full run metadata and per-symbol rows for a single run_id."""
    hdr = conn.execute(RUN_HEADER_SQL, (run_id,)).fetchone()
    if hdr is None:
        return None
    summary = RunSummary(
        run_id=hdr[0] if isinstance(hdr[0], UUID) else UUID(str(hdr[0])),
        trigger_type=str(hdr[1]),
        mode=str(hdr[2]),
        status=str(hdr[3]),
        quality_status=str(hdr[4]) if hdr[4] is not None else None,
        started_at=hdr[5],
        ended_at=hdr[6],
        symbols_requested=int(hdr[7]),
        symbols_succeeded=int(hdr[8]),
        symbols_no_new_data=int(hdr[9]),
        symbols_failed=int(hdr[10]),
        symbols_quarantined=int(hdr[11]),
        symbols_deferred=int(hdr[12]),
        rows_extracted=int(hdr[13]),
        rows_loaded=int(hdr[14]),
        rows_rejected=int(hdr[15]),
        error_type=str(hdr[21]) if hdr[21] is not None else None,
        error_message=str(hdr[22]) if hdr[22] is not None else None,
    )
    sym_rows = conn.execute(RUN_SYMBOLS_SQL, (run_id,)).fetchall()
    symbols = [
        SymbolRunDetail(
            symbol=str(r[0]),
            provider=str(r[1]),
            batch_no=int(r[2]) if r[2] is not None else None,
            status=str(r[3]),
            rows_extracted=int(r[4]),
            rows_rejected=int(r[5]),
            duplicates_removed=int(r[6]),
            rows_inserted=int(r[7]),
            rows_updated=int(r[8]),
            rows_unchanged=int(r[9]),
            rows_loaded=int(r[10]),
            rows_recalculated=int(r[11]),
            error_type=str(r[12]) if r[12] is not None else None,
            error_message=str(r[13]) if r[13] is not None else None,
        )
        for r in sym_rows
    ]
    return RunDetails(run=summary, symbols=symbols)


def fetch_quality_report(conn: psycopg.Connection[Any], run_id: UUID) -> QualityReport | None:
    """UC-14: Summarize pass/warn/fail counts and non-pass check details for a run."""
    status_row = conn.execute(QUALITY_RUN_STATUS_SQL, (run_id,)).fetchone()
    if status_row is None:
        return None
    quality_status = str(status_row[0]) if status_row[0] is not None else None
    if quality_status == "skipped" or quality_status is None:
        return QualityReport(
            run_id=run_id,
            quality_status=quality_status,
            pass_count=0,
            warn_count=0,
            fail_count=0,
            non_pass_checks=[],
        )

    rows = conn.execute(QUALITY_RESULTS_SQL, (run_id,)).fetchall()
    pass_count = sum(1 for r in rows if r[2] == "pass")
    warn_count = sum(1 for r in rows if r[2] == "warn")
    fail_count = sum(1 for r in rows if r[2] == "fail")
    non_pass = [
        QualityCheckDetail(
            check_name=str(r[0]),
            symbol=str(r[1]) if r[1] is not None else None,
            status=str(r[2]),
            measured_value=float(r[3]) if r[3] is not None else None,
            warn_threshold=float(r[4]) if r[4] is not None else None,
            fail_threshold=float(r[5]) if r[5] is not None else None,
            message=str(r[6]) if r[6] is not None else None,
        )
        for r in rows
        if r[2] != "pass"
    ]
    return QualityReport(
        run_id=run_id,
        quality_status=quality_status,
        pass_count=pass_count,
        warn_count=warn_count,
        fail_count=fail_count,
        non_pass_checks=non_pass,
    )


def run_analytical_query(
    conn: psycopg.Connection[Any],
    query_name: str,
    *,
    sql_dir: Path = SQL_DIR,
) -> tuple[list[str], list[tuple[Any, ...]]]:
    """UC-15: Execute one documented analytical SQL query on the analytics schema."""
    if query_name not in ANALYTICAL_QUERIES:
        known = ", ".join(sorted(ANALYTICAL_QUERIES))
        raise ValueError(f"Unknown analytical query '{query_name}'. Available: {known}")
    sql_text = (sql_dir / ANALYTICAL_QUERIES[query_name]).read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql_text)
        columns = [desc.name for desc in cur.description] if cur.description else []
        rows = cur.fetchall() if cur.description else []
    return columns, rows
