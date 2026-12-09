from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

import psycopg

from app.models.market_data import DailyPriceRecord, NormalizedPricePoint, OverviewPriceStats

_ALLOWED_SORT_COLUMNS: dict[str, str] = {
    "trade_date": "f.trade_date",
    "symbol": "s.symbol",
    "open": "f.open",
    "high": "f.high",
    "low": "f.low",
    "close": "f.close",
    "adjusted_close": "f.adjusted_close",
    "volume": "f.volume",
    "daily_return": "f.daily_return",
    "cumulative_return": "f.cumulative_return",
    "ma_short": "f.ma_short",
    "ma_long": "f.ma_long",
    "vol_avg_short": "f.vol_avg_short",
    "vol_avg_long": "f.vol_avg_long",
    "volatility_long": "f.volatility_long",
    "rolling_high_long": "f.rolling_high_long",
    "rolling_low_long": "f.rolling_low_long",
}


def _opt_float(val: Any) -> float | None:
    return float(val) if val is not None else None


def _opt_int(val: Any) -> int | None:
    return int(val) if val is not None else None


def _to_daily_price(row: tuple[Any, ...]) -> DailyPriceRecord:
    return DailyPriceRecord(
        symbol=str(row[0]),
        exchange=str(row[1]),
        currency=str(row[2]) if row[2] is not None else None,
        trade_date=row[3],
        open=_opt_float(row[4]),
        high=_opt_float(row[5]),
        low=_opt_float(row[6]),
        close=float(row[7]),
        adjusted_close=_opt_float(row[8]),
        volume=_opt_int(row[9]),
        daily_return=_opt_float(row[10]),
        cumulative_return=_opt_float(row[11]),
        ma_short=_opt_float(row[12]),
        ma_long=_opt_float(row[13]),
        vol_avg_short=_opt_float(row[14]),
        vol_avg_long=_opt_float(row[15]),
        volatility_long=_opt_float(row[16]),
        rolling_high_long=_opt_float(row[17]),
        rolling_low_long=_opt_float(row[18]),
        has_missing_values=bool(row[19]),
        is_preliminary=bool(row[20]),
    )


_BASE_SELECT = """
    SELECT s.symbol,
           s.exchange,
           s.currency,
           f.trade_date,
           f.open,
           f.high,
           f.low,
           f.close,
           f.adjusted_close,
           f.volume,
           f.daily_return,
           f.cumulative_return,
           f.ma_short,
           f.ma_long,
           f.vol_avg_short,
           f.vol_avg_long,
           f.volatility_long,
           f.rolling_high_long,
           f.rolling_low_long,
           f.has_missing_values,
           f.is_preliminary
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
"""


class PricesRepository:
    """Repository for `analytics.fact_daily_prices`."""

    def get_symbol_prices(
        self,
        conn: psycopg.Connection[Any],
        *,
        symbol: str,
        start_date: date,
        end_date: date,
        include_preliminary: bool = False,
        sort_order: str = "asc",
        limit: int = 1000,
        offset: int = 0,
    ) -> tuple[list[DailyPriceRecord], int]:
        direction = "DESC" if sort_order.lower() == "desc" else "ASC"
        where_clause = """
            WHERE UPPER(s.symbol) = UPPER(%s)
              AND f.trade_date BETWEEN %s AND %s
              AND (%s OR NOT f.is_preliminary)
        """
        params: tuple[Any, ...] = (symbol.strip(), start_date, end_date, include_preliminary)

        count_sql = f"""
            SELECT count(*)
            FROM analytics.fact_daily_prices f
            JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
            {where_clause}
        """
        total_row = conn.execute(count_sql, params).fetchone()
        total = int(total_row[0]) if total_row else 0

        data_sql = f"""
            {_BASE_SELECT}
            {where_clause}
            ORDER BY f.trade_date {direction}
            LIMIT %s OFFSET %s
        """
        rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()
        return [_to_daily_price(row) for row in rows], total

    def query_market_data(
        self,
        conn: psycopg.Connection[Any],
        *,
        symbols: Sequence[str] | None = None,
        exchange: str | None = None,
        search: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        include_preliminary: bool = False,
        sort_by: str = "trade_date",
        sort_order: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DailyPriceRecord], int]:
        conditions: list[str] = []
        params: list[Any] = []

        if symbols:
            normalized = [s.strip().upper() for s in symbols if s.strip()]
            if normalized:
                conditions.append("UPPER(s.symbol) = ANY(%s)")
                params.append(normalized)
        if exchange:
            conditions.append("UPPER(s.exchange) = UPPER(%s)")
            params.append(exchange.strip())
        if search:
            conditions.append("(s.symbol ILIKE %s OR COALESCE(s.name, '') ILIKE %s)")
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])
        if start_date is not None:
            conditions.append("f.trade_date >= %s")
            params.append(start_date)
        if end_date is not None:
            conditions.append("f.trade_date <= %s")
            params.append(end_date)
        if not include_preliminary:
            conditions.append("NOT f.is_preliminary")

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        count_sql = f"""
            SELECT count(*)
            FROM analytics.fact_daily_prices f
            JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
            {where_sql}
        """
        total_row = conn.execute(count_sql, tuple(params)).fetchone()
        total = int(total_row[0]) if total_row else 0

        sort_col = _ALLOWED_SORT_COLUMNS.get(sort_by, "f.trade_date")
        direction = "ASC" if sort_order.lower() == "asc" else "DESC"

        data_sql = f"""
            {_BASE_SELECT}
            {where_sql}
            ORDER BY {sort_col} {direction} NULLS LAST, f.trade_date DESC, s.symbol ASC
            LIMIT %s OFFSET %s
        """
        rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()
        return [_to_daily_price(row) for row in rows], total

    def get_overview_stats(self, conn: psycopg.Connection[Any]) -> OverviewPriceStats:
        row = conn.execute(
            """
            SELECT count(*),
                   max(trade_date),
                   max(trade_date) FILTER (WHERE NOT is_preliminary)
            FROM analytics.fact_daily_prices
            """
        ).fetchone()
        if row is None:
            return OverviewPriceStats(total_records=0, latest_trading_date=None, latest_final_trading_date=None)
        return OverviewPriceStats(
            total_records=int(row[0]),
            latest_trading_date=row[1],
            latest_final_trading_date=row[2],
        )

    def get_multi_symbol_closes(
        self,
        conn: psycopg.Connection[Any],
        *,
        symbols: Sequence[str],
        start_date: date,
        end_date: date,
        include_preliminary: bool = False,
    ) -> list[NormalizedPricePoint]:
        normalized = [s.strip().upper() for s in symbols if s.strip()]
        if not normalized:
            return []
        rows = conn.execute(
            """
            SELECT s.symbol, f.trade_date, f.close, f.is_preliminary
            FROM analytics.fact_daily_prices f
            JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
            WHERE UPPER(s.symbol) = ANY(%s)
              AND f.trade_date BETWEEN %s AND %s
              AND (%s OR NOT f.is_preliminary)
            ORDER BY s.symbol ASC, f.trade_date ASC
            """,
            (normalized, start_date, end_date, include_preliminary),
        ).fetchall()
        return [
            NormalizedPricePoint(
                symbol=str(r[0]),
                trade_date=r[1],
                close=float(r[2]),
                is_preliminary=bool(r[3]),
            )
            for r in rows
        ]
