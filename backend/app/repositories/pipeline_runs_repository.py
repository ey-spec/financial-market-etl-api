from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

import psycopg

from app.models.pipeline import PipelineRunRecord, PipelineRunSymbolRecord

_RUN_COLUMNS = """
    run_id,
    airflow_dag_id,
    airflow_run_id,
    trigger_type,
    mode,
    status,
    quality_status,
    params,
    started_at,
    ended_at,
    created_at,
    symbols_requested,
    symbols_succeeded,
    symbols_no_new_data,
    symbols_failed,
    symbols_quarantined,
    symbols_deferred,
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
"""


def _to_run_record(row: tuple[Any, ...]) -> PipelineRunRecord:
    return PipelineRunRecord(
        run_id=row[0] if isinstance(row[0], UUID) else UUID(str(row[0])),
        airflow_dag_id=str(row[1]) if row[1] is not None else None,
        airflow_run_id=str(row[2]) if row[2] is not None else None,
        trigger_type=str(row[3]),
        mode=str(row[4]),
        status=str(row[5]),
        quality_status=str(row[6]) if row[6] is not None else None,
        params=dict(row[7]) if isinstance(row[7], dict) else {},
        started_at=row[8],
        ended_at=row[9],
        created_at=row[10],
        symbols_requested=int(row[11]),
        symbols_succeeded=int(row[12]),
        symbols_no_new_data=int(row[13]),
        symbols_failed=int(row[14]),
        symbols_quarantined=int(row[15]),
        symbols_deferred=int(row[16]),
        rows_extracted=int(row[17]),
        rows_rejected=int(row[18]),
        duplicates_removed=int(row[19]),
        rows_inserted=int(row[20]),
        rows_updated=int(row[21]),
        rows_unchanged=int(row[22]),
        rows_loaded=int(row[23]),
        rows_recalculated=int(row[24]),
        error_type=str(row[25]) if row[25] is not None else None,
        error_message=str(row[26]) if row[26] is not None else None,
    )


def _to_symbol_run_record(row: tuple[Any, ...]) -> PipelineRunSymbolRecord:
    return PipelineRunSymbolRecord(
        run_id=row[0] if isinstance(row[0], UUID) else UUID(str(row[0])),
        symbol=str(row[1]),
        provider=str(row[2]),
        batch_no=int(row[3]) if row[3] is not None else None,
        status=str(row[4]),
        rows_extracted=int(row[5]),
        rows_rejected=int(row[6]),
        duplicates_removed=int(row[7]),
        rows_inserted=int(row[8]),
        rows_updated=int(row[9]),
        rows_unchanged=int(row[10]),
        rows_loaded=int(row[11]),
        rows_recalculated=int(row[12]),
        error_type=str(row[13]) if row[13] is not None else None,
        error_message=str(row[14]) if row[14] is not None else None,
        started_at=row[15],
        ended_at=row[16],
        updated_at=row[17],
    )


class PipelineRunsRepository:
    """Repository for `ops.pipeline_runs` and `ops.pipeline_run_symbols`."""

    def list_runs(
        self,
        conn: psycopg.Connection[Any],
        *,
        status: str | None = None,
        mode: str | None = None,
        trigger_type: str | None = None,
        started_from: date | None = None,
        started_to: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[PipelineRunRecord], int]:
        conditions: list[str] = []
        params: list[Any] = []

        if status:
            conditions.append("status = %s")
            params.append(status.strip().lower())
        if mode:
            conditions.append("mode = %s")
            params.append(mode.strip().lower())
        if trigger_type:
            conditions.append("trigger_type = %s")
            params.append(trigger_type.strip().lower())
        if started_from is not None:
            conditions.append("COALESCE(started_at, created_at)::date >= %s")
            params.append(started_from)
        if started_to is not None:
            conditions.append("COALESCE(started_at, created_at)::date <= %s")
            params.append(started_to)

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        count_sql = f"SELECT count(*) FROM ops.pipeline_runs {where_sql}"
        total_row = conn.execute(count_sql, tuple(params)).fetchone()
        total = int(total_row[0]) if total_row else 0

        data_sql = f"""
            SELECT {_RUN_COLUMNS}
            FROM ops.pipeline_runs
            {where_sql}
            ORDER BY created_at DESC, run_id DESC
            LIMIT %s OFFSET %s
        """
        rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()
        return [_to_run_record(row) for row in rows], total

    def get_run(self, conn: psycopg.Connection[Any], run_id: UUID) -> PipelineRunRecord | None:
        row = conn.execute(
            f"SELECT {_RUN_COLUMNS} FROM ops.pipeline_runs WHERE run_id = %s",
            (run_id,),
        ).fetchone()
        return _to_run_record(row) if row is not None else None

    def get_latest_run(self, conn: psycopg.Connection[Any]) -> PipelineRunRecord | None:
        row = conn.execute(
            f"SELECT {_RUN_COLUMNS} FROM ops.pipeline_runs ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        return _to_run_record(row) if row is not None else None

    def get_latest_successful_run(self, conn: psycopg.Connection[Any]) -> PipelineRunRecord | None:
        row = conn.execute(
            f"""
            SELECT {_RUN_COLUMNS}
            FROM ops.pipeline_runs
            WHERE status = 'success'
            ORDER BY ended_at DESC NULLS LAST, created_at DESC
            LIMIT 1
            """
        ).fetchone()
        return _to_run_record(row) if row is not None else None

    def get_run_symbols(
        self,
        conn: psycopg.Connection[Any],
        run_id: UUID,
        *,
        status: str | None = None,
    ) -> list[PipelineRunSymbolRecord]:
        conditions = ["run_id = %s"]
        params: list[Any] = [run_id]
        if status:
            conditions.append("status = %s")
            params.append(status.strip().lower())
        sql = f"""
            SELECT run_id,
                   symbol,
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
                   error_message,
                   started_at,
                   ended_at,
                   updated_at
            FROM ops.pipeline_run_symbols
            WHERE {' AND '.join(conditions)}
            ORDER BY batch_no ASC NULLS LAST, symbol ASC
        """
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [_to_symbol_run_record(row) for row in rows]
