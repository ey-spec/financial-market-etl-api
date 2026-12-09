from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg

from app.models.quality import ApiUsageRecord, SymbolWatermarkRecord


class SystemRepository:
    """Repository for operational health, API credit usage, and symbol watermarks."""

    def get_as_of_timestamp(self, conn: psycopg.Connection[Any]) -> datetime | None:
        row = conn.execute(
            """
            SELECT max(ended_at)
            FROM ops.pipeline_runs
            WHERE status = 'success'
            """
        ).fetchone()
        return row[0] if row else None

    def get_api_usage(self, conn: psycopg.Connection[Any], *, limit: int = 30) -> list[ApiUsageRecord]:
        rows = conn.execute(
            """
            SELECT provider, usage_date, credits_used, updated_at
            FROM ops.api_usage
            ORDER BY usage_date DESC, provider ASC
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
        return [
            ApiUsageRecord(
                provider=str(r[0]),
                usage_date=r[1],
                credits_used=int(r[2]),
                updated_at=r[3],
            )
            for r in rows
        ]

    def get_watermarks(self, conn: psycopg.Connection[Any]) -> list[SymbolWatermarkRecord]:
        rows = conn.execute(
            """
            SELECT s.symbol,
                   s.exchange,
                   s.primary_provider,
                   w.last_loaded_date,
                   w.run_id,
                   w.updated_at
            FROM ops.symbol_watermark w
            JOIN analytics.dim_symbol s ON s.symbol_id = w.symbol_id
            ORDER BY s.symbol ASC
            """
        ).fetchall()
        return [
            SymbolWatermarkRecord(
                symbol=str(r[0]),
                exchange=str(r[1]),
                primary_provider=str(r[2]),
                last_loaded_date=r[3],
                run_id=r[4] if (r[4] is None or isinstance(r[4], UUID)) else UUID(str(r[4])),
                updated_at=r[5],
            )
            for r in rows
        ]
