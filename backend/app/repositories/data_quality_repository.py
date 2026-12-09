from __future__ import annotations

from typing import Any
from uuid import UUID

import psycopg

from app.models.quality import QualityCheckRecord, QualityRunSummaryRecord


def _opt_float(val: Any) -> float | None:
    return float(val) if val is not None else None


def _to_quality_check(row: tuple[Any, ...]) -> QualityCheckRecord:
    return QualityCheckRecord(
        result_id=int(row[0]),
        run_id=row[1] if isinstance(row[1], UUID) else UUID(str(row[1])),
        check_name=str(row[2]),
        symbol=str(row[3]) if row[3] is not None else None,
        status=str(row[4]),
        measured_value=_opt_float(row[5]),
        warn_threshold=_opt_float(row[6]),
        fail_threshold=_opt_float(row[7]),
        message=str(row[8]) if row[8] is not None else None,
        checked_at=row[9],
    )


class DataQualityRepository:
    """Repository for `ops.quality_results` and run-level quality summaries."""

    def get_run_checks(
        self,
        conn: psycopg.Connection[Any],
        run_id: UUID,
    ) -> list[QualityCheckRecord]:
        sql = """
            SELECT qr.result_id,
                   qr.run_id,
                   qr.check_name,
                   s.symbol,
                   qr.status,
                   qr.measured_value,
                   qr.warn_threshold,
                   qr.fail_threshold,
                   qr.message,
                   qr.checked_at
            FROM ops.quality_results qr
            LEFT JOIN analytics.dim_symbol s ON s.symbol_id = qr.symbol_id
            WHERE qr.run_id = %s
            ORDER BY
                CASE qr.status WHEN 'fail' THEN 0 WHEN 'warn' THEN 1 ELSE 2 END,
                qr.check_name ASC,
                s.symbol ASC NULLS LAST
        """
        rows = conn.execute(sql, (run_id,)).fetchall()
        return [_to_quality_check(row) for row in rows]

    def list_checks(
        self,
        conn: psycopg.Connection[Any],
        *,
        run_id: UUID | None = None,
        symbol: str | None = None,
        status: str | None = None,
        check_name: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[QualityCheckRecord], int]:
        conditions: list[str] = []
        params: list[Any] = []

        if run_id is not None:
            conditions.append("qr.run_id = %s")
            params.append(run_id)
        if symbol:
            conditions.append("UPPER(s.symbol) = UPPER(%s)")
            params.append(symbol.strip())
        if status:
            conditions.append("qr.status = %s")
            params.append(status.strip().lower())
        if check_name:
            conditions.append("qr.check_name = %s")
            params.append(check_name.strip())

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        count_sql = f"""
            SELECT count(*)
            FROM ops.quality_results qr
            LEFT JOIN analytics.dim_symbol s ON s.symbol_id = qr.symbol_id
            {where_sql}
        """
        total_row = conn.execute(count_sql, tuple(params)).fetchone()
        total = int(total_row[0]) if total_row else 0

        data_sql = f"""
            SELECT qr.result_id,
                   qr.run_id,
                   qr.check_name,
                   s.symbol,
                   qr.status,
                   qr.measured_value,
                   qr.warn_threshold,
                   qr.fail_threshold,
                   qr.message,
                   qr.checked_at
            FROM ops.quality_results qr
            LEFT JOIN analytics.dim_symbol s ON s.symbol_id = qr.symbol_id
            {where_sql}
            ORDER BY qr.checked_at DESC,
                     CASE qr.status WHEN 'fail' THEN 0 WHEN 'warn' THEN 1 ELSE 2 END,
                     qr.result_id DESC
            LIMIT %s OFFSET %s
        """
        rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()
        return [_to_quality_check(row) for row in rows], total

    def get_quality_history(
        self,
        conn: psycopg.Connection[Any],
        *,
        limit: int = 25,
    ) -> list[QualityRunSummaryRecord]:
        sql = """
            SELECT pr.run_id,
                   pr.mode,
                   pr.trigger_type,
                   pr.status,
                   pr.quality_status,
                   pr.started_at,
                   pr.ended_at,
                   count(qr.result_id) FILTER (WHERE qr.status = 'pass') AS pass_count,
                   count(qr.result_id) FILTER (WHERE qr.status = 'warn') AS warn_count,
                   count(qr.result_id) FILTER (WHERE qr.status = 'fail') AS fail_count,
                   count(qr.result_id)                                   AS total_checks
            FROM ops.pipeline_runs pr
            LEFT JOIN ops.quality_results qr ON qr.run_id = pr.run_id
            GROUP BY pr.run_id, pr.mode, pr.trigger_type, pr.status,
                     pr.quality_status, pr.started_at, pr.ended_at, pr.created_at
            ORDER BY pr.created_at DESC
            LIMIT %s
        """
        rows = conn.execute(sql, (limit,)).fetchall()
        return [
            QualityRunSummaryRecord(
                run_id=r[0] if isinstance(r[0], UUID) else UUID(str(r[0])),
                mode=str(r[1]),
                trigger_type=str(r[2]),
                run_status=str(r[3]),
                quality_status=str(r[4]) if r[4] is not None else None,
                started_at=r[5],
                ended_at=r[6],
                pass_count=int(r[7]),
                warn_count=int(r[8]),
                fail_count=int(r[9]),
                total_checks=int(r[10]),
            )
            for r in rows
        ]

    def list_distinct_check_names(self, conn: psycopg.Connection[Any]) -> list[str]:
        rows = conn.execute(
            "SELECT DISTINCT check_name FROM ops.quality_results ORDER BY check_name ASC"
        ).fetchall()
        return [str(r[0]) for r in rows]
