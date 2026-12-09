from __future__ import annotations

from typing import Any

import psycopg

from app.models.symbol import SymbolRecord


def _to_symbol_record(row: tuple[Any, ...]) -> SymbolRecord:
    return SymbolRecord(
        symbol_id=int(row[0]),
        symbol=str(row[1]),
        name=str(row[2]) if row[2] is not None else None,
        exchange=str(row[3]),
        mic_code=str(row[4]) if row[4] is not None else None,
        currency=str(row[5]) if row[5] is not None else None,
        exchange_timezone=str(row[6]) if row[6] is not None else None,
        instrument_type=str(row[7]) if row[7] is not None else None,
        primary_provider=str(row[8]),
        is_active=bool(row[9]),
        created_at=row[10],
        updated_at=row[11],
        last_loaded_date=row[12],
        latest_trade_date=row[13],
    )


class SymbolsRepository:
    """Repository for `analytics.dim_symbol` and symbol watermark metadata."""

    def list_symbols(
        self,
        conn: psycopg.Connection[Any],
        *,
        exchange: str | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[SymbolRecord], int]:
        conditions: list[str] = []
        params: list[Any] = []

        if exchange:
            conditions.append("UPPER(s.exchange) = UPPER(%s)")
            params.append(exchange.strip())
        if is_active is not None:
            conditions.append("s.is_active = %s")
            params.append(is_active)
        if search:
            conditions.append("(s.symbol ILIKE %s OR COALESCE(s.name, '') ILIKE %s)")
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        count_sql = f"SELECT count(*) FROM analytics.dim_symbol s {where_sql}"
        total_row = conn.execute(count_sql, tuple(params)).fetchone()
        total = int(total_row[0]) if total_row else 0

        data_sql = f"""
            SELECT s.symbol_id,
                   s.symbol,
                   s.name,
                   s.exchange,
                   s.mic_code,
                   s.currency,
                   s.exchange_timezone,
                   s.instrument_type,
                   s.primary_provider,
                   s.is_active,
                   s.created_at,
                   s.updated_at,
                   w.last_loaded_date,
                   lp.latest_trade_date
            FROM analytics.dim_symbol s
            LEFT JOIN ops.symbol_watermark w ON w.symbol_id = s.symbol_id
            LEFT JOIN (
                SELECT symbol_id, max(trade_date) AS latest_trade_date
                FROM analytics.fact_daily_prices
                GROUP BY symbol_id
            ) lp ON lp.symbol_id = s.symbol_id
            {where_sql}
            ORDER BY s.symbol ASC
            LIMIT %s OFFSET %s
        """
        rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()
        return [_to_symbol_record(row) for row in rows], total

    def get_symbol(self, conn: psycopg.Connection[Any], symbol: str) -> SymbolRecord | None:
        sql = """
            SELECT s.symbol_id,
                   s.symbol,
                   s.name,
                   s.exchange,
                   s.mic_code,
                   s.currency,
                   s.exchange_timezone,
                   s.instrument_type,
                   s.primary_provider,
                   s.is_active,
                   s.created_at,
                   s.updated_at,
                   w.last_loaded_date,
                   lp.latest_trade_date
            FROM analytics.dim_symbol s
            LEFT JOIN ops.symbol_watermark w ON w.symbol_id = s.symbol_id
            LEFT JOIN (
                SELECT symbol_id, max(trade_date) AS latest_trade_date
                FROM analytics.fact_daily_prices
                GROUP BY symbol_id
            ) lp ON lp.symbol_id = s.symbol_id
            WHERE UPPER(s.symbol) = UPPER(%s)
            ORDER BY (s.symbol = %s) DESC
            LIMIT 1
        """
        cleaned = symbol.strip()
        row = conn.execute(sql, (cleaned, cleaned)).fetchone()
        return _to_symbol_record(row) if row is not None else None

    def list_exchanges(self, conn: psycopg.Connection[Any]) -> list[str]:
        rows = conn.execute(
            "SELECT DISTINCT exchange FROM analytics.dim_symbol ORDER BY exchange ASC"
        ).fetchall()
        return [str(r[0]) for r in rows]

    def count_active_symbols(self, conn: psycopg.Connection[Any]) -> int:
        row = conn.execute(
            "SELECT count(*) FROM analytics.dim_symbol WHERE is_active = true"
        ).fetchone()
        return int(row[0]) if row else 0
