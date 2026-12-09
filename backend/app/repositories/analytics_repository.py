from __future__ import annotations

from datetime import date
from typing import Any

import psycopg

from app.models.analytics import (
    BestWorstDayRecord,
    MonthlyVolumeRecord,
    RollingReturnRecord,
    SymbolVolumeStatsRecord,
    TopMoverRecord,
)


def _opt_float(val: Any) -> float | None:
    return float(val) if val is not None else None


def _opt_int(val: Any) -> int | None:
    return int(val) if val is not None else None


class AnalyticsRepository:
    """Repository for materialized views and documented analytical SQL queries."""

    def get_top_movers(self, conn: psycopg.Connection[Any]) -> list[TopMoverRecord]:
        sql = """
            SELECT m.symbol_id,
                   m.symbol,
                   s.name,
                   s.exchange,
                   s.currency,
                   m.period_start,
                   m.period_end,
                   m.start_close,
                   m.end_close,
                   m.period_return,
                   m.rows_in_period,
                   rank() OVER (ORDER BY m.period_return DESC) AS gainer_rank,
                   rank() OVER (ORDER BY m.period_return ASC)  AS loser_rank
            FROM analytics.mv_top_movers_30d m
            JOIN analytics.dim_symbol s ON s.symbol_id = m.symbol_id
            ORDER BY m.period_return DESC, m.symbol ASC
        """
        rows = conn.execute(sql).fetchall()
        return [
            TopMoverRecord(
                symbol_id=int(r[0]),
                symbol=str(r[1]),
                name=str(r[2]) if r[2] is not None else None,
                exchange=str(r[3]),
                currency=str(r[4]) if r[4] is not None else None,
                period_start=r[5],
                period_end=r[6],
                start_close=float(r[7]),
                end_close=float(r[8]),
                period_return=float(r[9]),
                rows_in_period=int(r[10]),
                gainer_rank=int(r[11]),
                loser_rank=int(r[12]),
            )
            for r in rows
        ]

    def get_monthly_volume(
        self,
        conn: psycopg.Connection[Any],
        *,
        symbol: str | None = None,
        from_month: date | None = None,
        to_month: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[MonthlyVolumeRecord], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if symbol:
            conditions.append("UPPER(m.symbol) = UPPER(%s)")
            params.append(symbol.strip())
        if from_month is not None:
            conditions.append("m.month_start >= date_trunc('month', %s::date)::date")
            params.append(from_month)
        if to_month is not None:
            conditions.append("m.month_start <= date_trunc('month', %s::date)::date")
            params.append(to_month)

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        count_sql = f"SELECT count(*) FROM analytics.mv_monthly_volume m {where_sql}"
        total_row = conn.execute(count_sql, tuple(params)).fetchone()
        total = int(total_row[0]) if total_row else 0

        data_sql = f"""
            WITH mm AS (
                SELECT f.symbol_id,
                       date_trunc('month', f.trade_date)::date AS month_start,
                       min(f.volume)                           AS min_volume,
                       max(f.volume)                           AS max_volume
                FROM analytics.fact_daily_prices f
                WHERE NOT f.is_preliminary
                  AND f.volume IS NOT NULL
                GROUP BY f.symbol_id, date_trunc('month', f.trade_date)
            )
            SELECT m.symbol_id,
                   m.symbol,
                   m.month_start,
                   m.avg_volume,
                   mm.min_volume,
                   mm.max_volume,
                   m.trading_days,
                   m.prev_month_avg_volume,
                   m.change_vs_prev_month
            FROM analytics.mv_monthly_volume m
            LEFT JOIN mm ON mm.symbol_id = m.symbol_id AND mm.month_start = m.month_start
            {where_sql}
            ORDER BY m.symbol ASC, m.month_start DESC
            LIMIT %s OFFSET %s
        """
        rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()
        items = [
            MonthlyVolumeRecord(
                symbol_id=int(r[0]),
                symbol=str(r[1]),
                month_start=r[2],
                avg_volume=float(r[3]),
                min_volume=_opt_int(r[4]),
                max_volume=_opt_int(r[5]),
                trading_days=int(r[6]),
                prev_month_avg_volume=_opt_float(r[7]),
                change_vs_prev_month=_opt_float(r[8]),
            )
            for r in rows
        ]
        return items, total

    def get_best_worst_days(
        self,
        conn: psycopg.Connection[Any],
        *,
        symbol: str | None = None,
    ) -> list[BestWorstDayRecord]:
        where_sql = "WHERE UPPER(symbol) = UPPER(%s)" if symbol else ""
        params: tuple[Any, ...] = (symbol.strip(),) if symbol else ()
        sql = f"""
            SELECT symbol_id,
                   symbol,
                   trade_date,
                   daily_return,
                   best_rank,
                   worst_rank,
                   CASE
                       WHEN best_rank <= 5 AND worst_rank <= 5 THEN 'both'
                       WHEN best_rank <= 5 THEN 'best'
                       ELSE 'worst'
                   END AS bucket
            FROM analytics.mv_best_worst_days
            {where_sql}
            ORDER BY symbol ASC, daily_return DESC, trade_date ASC
        """
        rows = conn.execute(sql, params).fetchall()
        return [
            BestWorstDayRecord(
                symbol_id=int(r[0]),
                symbol=str(r[1]),
                trade_date=r[2],
                daily_return=float(r[3]),
                best_rank=int(r[4]),
                worst_rank=int(r[5]),
                bucket=str(r[6]),
            )
            for r in rows
        ]

    def get_volume_stats(
        self,
        conn: psycopg.Connection[Any],
        *,
        symbol: str | None = None,
    ) -> list[SymbolVolumeStatsRecord]:
        where_sql = "WHERE UPPER(symbol) = UPPER(%s)" if symbol else ""
        params: tuple[Any, ...] = (symbol.strip(),) if symbol else ()
        sql = f"""
            SELECT symbol_id,
                   symbol,
                   avg_volume,
                   min_volume,
                   max_volume,
                   trading_days
            FROM analytics.mv_symbol_volume_stats
            {where_sql}
            ORDER BY symbol ASC
        """
        rows = conn.execute(sql, params).fetchall()
        return [
            SymbolVolumeStatsRecord(
                symbol_id=int(r[0]),
                symbol=str(r[1]),
                avg_volume=float(r[2]),
                min_volume=int(r[3]),
                max_volume=int(r[4]),
                trading_days=int(r[5]),
            )
            for r in rows
        ]

    def get_rolling_returns(
        self,
        conn: psycopg.Connection[Any],
        *,
        symbol: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> tuple[list[RollingReturnRecord], int]:
        # Matches sql/03_rolling_returns.sql: window is computed over all non-preliminary rows before date filtering
        inner_where = "WHERE NOT f.is_preliminary"
        params: list[Any] = []
        if symbol:
            inner_where += " AND UPPER(s.symbol) = UPPER(%s)"
            params.append(symbol.strip())

        outer_conditions: list[str] = []
        if start_date is not None:
            outer_conditions.append("trade_date >= %s")
            params.append(start_date)
        if end_date is not None:
            outer_conditions.append("trade_date <= %s")
            params.append(end_date)
        outer_where = f"WHERE {' AND '.join(outer_conditions)}" if outer_conditions else ""

        cte_sql = f"""
            WITH ordered_prices AS (
                SELECT f.symbol_id,
                       s.symbol,
                       f.trade_date,
                       f.close,
                       lag(f.close, 7)  OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date) AS close_7_rows_ago,
                       lag(f.close, 30) OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date) AS close_30_rows_ago
                FROM analytics.fact_daily_prices f
                JOIN analytics.dim_symbol s USING (symbol_id)
                {inner_where}
            ),
            computed AS (
                SELECT symbol,
                       trade_date,
                       close,
                       ((close / NULLIF(close_7_rows_ago, 0)) - 1)::numeric(18, 8)  AS rolling_return_7d,
                       ((close / NULLIF(close_30_rows_ago, 0)) - 1)::numeric(18, 8) AS rolling_return_30d
                FROM ordered_prices
            )
        """

        count_sql = f"{cte_sql} SELECT count(*) FROM computed {outer_where}"
        total_row = conn.execute(count_sql, tuple(params)).fetchone()
        total = int(total_row[0]) if total_row else 0

        data_sql = f"""
            {cte_sql}
            SELECT symbol, trade_date, close, rolling_return_7d, rolling_return_30d
            FROM computed
            {outer_where}
            ORDER BY trade_date DESC, symbol ASC
            LIMIT %s OFFSET %s
        """
        rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()
        items = [
            RollingReturnRecord(
                symbol=str(r[0]),
                trade_date=r[1],
                close=float(r[2]),
                rolling_return_7d=_opt_float(r[3]),
                rolling_return_30d=_opt_float(r[4]),
            )
            for r in rows
        ]
        return items, total
