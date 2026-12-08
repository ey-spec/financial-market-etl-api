# etl/pipeline/run.py
"""Run lifecycle for ops.pipeline_runs: shared by the CLI script and the Airflow DAG (Facade)."""

from collections.abc import Iterable
from typing import Any, Literal
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from etl.extract import PlannedBatch

Mode = Literal["incremental", "backfill", "reprocess"]
Trigger = Literal["scheduled", "manual", "api"]

CREATE_RUN_SQL = """
INSERT INTO ops.pipeline_runs (trigger_type, mode, status, params, started_at, symbols_requested, airflow_dag_id, airflow_run_id)
VALUES (%s, %s, 'running', %s, now(), %s, %s, %s)
RETURNING run_id
"""

FIND_BY_AIRFLOW_RUN_SQL = "SELECT run_id FROM ops.pipeline_runs WHERE airflow_run_id = %s"

CREATE_SYMBOL_ROW_SQL = "INSERT INTO ops.pipeline_run_symbols (run_id, symbol, provider, batch_no) VALUES (%s, %s, %s, %s)"

# Symbols never reached (for example after an authentication error) must not stay 'pending' forever
FAIL_PENDING_SQL = """
UPDATE ops.pipeline_run_symbols
SET status = 'failed', error_type = 'NotProcessed', error_message = 'Run stopped before this symbol was processed', ended_at = now(), updated_at = now()
WHERE run_id = %s AND status = 'pending'
"""

ANY_FAILED_SQL = "SELECT 1 FROM ops.pipeline_run_symbols WHERE run_id = %s AND status = 'failed' LIMIT 1"

FIRST_SYMBOL_ERROR_SQL = """
SELECT error_type, error_message
FROM ops.pipeline_run_symbols
WHERE run_id = %s AND status = 'failed' AND error_type IS NOT NULL
ORDER BY updated_at ASC
LIMIT 1
"""

FINALIZE_SQL = """
UPDATE ops.pipeline_runs r
SET status = %s,
    error_type = %s,
    error_message = %s,
    ended_at = now(),
    symbols_requested = t.n,
    symbols_succeeded = t.succeeded,
    symbols_no_new_data = t.no_new_data,
    symbols_failed = t.failed,
    symbols_quarantined = t.quarantined,
    symbols_deferred = t.deferred,
    rows_extracted = t.rows_extracted,
    rows_rejected = t.rows_rejected,
    duplicates_removed = t.duplicates_removed,
    rows_inserted = t.rows_inserted,
    rows_updated = t.rows_updated,
    rows_unchanged = t.rows_unchanged,
    rows_loaded = t.rows_loaded,
    rows_recalculated = t.rows_recalculated
FROM (
    SELECT count(*) AS n,
           count(*) FILTER (WHERE status = 'success') AS succeeded,
           count(*) FILTER (WHERE status = 'no_new_data') AS no_new_data,
           count(*) FILTER (WHERE status = 'failed') AS failed,
           count(*) FILTER (WHERE status = 'quarantined') AS quarantined,
           count(*) FILTER (WHERE status = 'deferred') AS deferred,
           coalesce(sum(rows_extracted), 0) AS rows_extracted,
           coalesce(sum(rows_rejected), 0) AS rows_rejected,
           coalesce(sum(duplicates_removed), 0) AS duplicates_removed,
           coalesce(sum(rows_inserted), 0) AS rows_inserted,
           coalesce(sum(rows_updated), 0) AS rows_updated,
           coalesce(sum(rows_unchanged), 0) AS rows_unchanged,
           coalesce(sum(rows_loaded), 0) AS rows_loaded,
           coalesce(sum(rows_recalculated), 0) AS rows_recalculated
    FROM ops.pipeline_run_symbols
    WHERE run_id = %s
) t
WHERE r.run_id = %s
RETURNING r.status
"""

SUMMARY_SQL = """
SELECT symbol, status, rows_extracted, rows_rejected, rows_inserted, rows_updated, rows_unchanged, rows_recalculated, error_message
FROM ops.pipeline_run_symbols
WHERE run_id = %s
ORDER BY symbol
"""


def create_run(
    conn: psycopg.Connection[Any],
    symbol_count: int,
    *,
    mode: Mode,
    trigger_type: Trigger,
    params: dict[str, Any] | None = None,
    airflow_dag_id: str | None = None,
    airflow_run_id: str | None = None,
) -> UUID:
    row = conn.execute(
        CREATE_RUN_SQL,
        (trigger_type, mode, Jsonb(params or {}), symbol_count, airflow_dag_id, airflow_run_id),
    ).fetchone()
    if row is None:
        raise RuntimeError("Could not create the pipeline run")
    run_id: UUID = row[0]
    return run_id


def find_run_by_airflow_id(conn: psycopg.Connection[Any], airflow_run_id: str) -> UUID | None:
    row = conn.execute(FIND_BY_AIRFLOW_RUN_SQL, (airflow_run_id,)).fetchone()
    if row is None:
        return None
    val = row[0]
    return val if isinstance(val, UUID) else UUID(str(val))


def register_batches(conn: psycopg.Connection[Any], run_id: UUID, batches: Iterable[PlannedBatch]) -> None:
    for batch in batches:
        for symbol in batch.symbols:
            conn.execute(CREATE_SYMBOL_ROW_SQL, (run_id, symbol, batch.provider, batch.batch_no))


def fail_pending(conn: psycopg.Connection[Any], run_id: UUID) -> None:
    conn.execute(FAIL_PENDING_SQL, (run_id,))


def finalize_run(
    conn: psycopg.Connection[Any],
    run_id: UUID,
    *,
    errored: bool,
    error_type: str | None = None,
    error_message: str | None = None,
) -> str:
    """Close the run: fail unreached symbols, aggregate counters, set the final status."""
    fail_pending(conn, run_id)
    any_failed = conn.execute(ANY_FAILED_SQL, (run_id,)).fetchone()
    status = "failed" if errored or any_failed else "success"
    final_error_type = error_type
    final_error_message = error_message
    if status == "failed" and final_error_type is None:
        sym_err = conn.execute(FIRST_SYMBOL_ERROR_SQL, (run_id,)).fetchone()
        if sym_err is not None:
            final_error_type = sym_err[0]
            final_error_message = sym_err[1]
        else:
            final_error_type = "PipelineRunFailed"
            final_error_message = "Pipeline run failed"
    conn.execute(FINALIZE_SQL, (status, final_error_type, final_error_message, run_id, run_id))
    return status


def fetch_run_summary(conn: psycopg.Connection[Any], run_id: UUID) -> list[tuple[Any, ...]]:
    return conn.execute(SUMMARY_SQL, (run_id,)).fetchall()