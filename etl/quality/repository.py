from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

import psycopg

from etl.quality.checks import CheckResult, QualityStatus

LOADED_SYMBOLS_SQL = """
SELECT s.symbol_id, s.symbol, prs.rows_extracted, prs.rows_rejected, prs.duplicates_removed,
       prs.rows_inserted + prs.rows_updated + prs.rows_unchanged
FROM ops.pipeline_run_symbols prs
LEFT JOIN analytics.dim_symbol s ON s.symbol = prs.symbol
WHERE prs.run_id = %s AND (prs.status = 'success' OR prs.rows_loaded > 0)
ORDER BY prs.symbol
"""

ROW_PROBLEMS_SQL = """
SELECT symbol_id,
       count(*) FILTER (WHERE close IS NULL OR trade_date IS NULL) AS null_required,
       count(*) FILTER (WHERE close <= 0 OR open <= 0 OR high <= 0 OR low <= 0 OR adjusted_close <= 0
                           OR volume < 0 OR high < low) AS invalid,
       count(*) FILTER (WHERE open IS NULL OR high IS NULL OR low IS NULL OR volume IS NULL) AS null_optional
FROM analytics.fact_daily_prices
WHERE run_id = %s AND symbol_id = ANY(%s)
GROUP BY symbol_id
"""

DUPLICATE_KEYS_SQL = """
SELECT symbol_id, count(*)
FROM (SELECT symbol_id FROM analytics.fact_daily_prices
      WHERE symbol_id = ANY(%s)
      GROUP BY symbol_id, trade_date HAVING count(*) > 1) d
GROUP BY symbol_id
"""

# All dates from the previous loaded bar before this run's min date through its max date (detects inter-run gaps)
DATES_IN_RANGE_SQL = """
WITH r AS (
    SELECT symbol_id, min(trade_date) AS lo, max(trade_date) AS hi
    FROM analytics.fact_daily_prices
    WHERE run_id = %s AND symbol_id = ANY(%s)
    GROUP BY symbol_id
),
bounds AS (
    SELECT r.symbol_id,
           COALESCE(
               (SELECT max(p.trade_date)
                FROM analytics.fact_daily_prices p
                WHERE p.symbol_id = r.symbol_id AND p.trade_date < r.lo),
               r.lo
           ) AS anchor_lo,
           r.hi
    FROM r
)
SELECT f.symbol_id, f.trade_date
FROM analytics.fact_daily_prices f
JOIN bounds b ON b.symbol_id = f.symbol_id
WHERE f.trade_date BETWEEN b.anchor_lo AND b.hi
"""

DELETE_RESULTS_SQL = "DELETE FROM ops.quality_results WHERE run_id = %s"

INSERT_RESULT_SQL = """
INSERT INTO ops.quality_results (run_id, check_name, symbol_id, status, measured_value, warn_threshold, fail_threshold, message)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""

SET_STATUS_SQL = "UPDATE ops.pipeline_runs SET quality_status = %s WHERE run_id = %s"


@dataclass(frozen=True)
class LoadedSymbol:
    symbol_id: int | None
    symbol: str
    rows_extracted: int
    rows_rejected: int
    duplicates_removed: int
    rows_accounted: int  # inserted + updated + unchanged


class QualityRepository:
    def fetch_loaded_symbols(self, conn: psycopg.Connection[Any], run_id: UUID) -> list[LoadedSymbol]:
        rows = conn.execute(LOADED_SYMBOLS_SQL, (run_id,)).fetchall()
        return [
            LoadedSymbol(int(r[0]) if r[0] is not None else None, str(r[1]), int(r[2]), int(r[3]), int(r[4]), int(r[5]))
            for r in rows
        ]

    def fetch_row_problems(self, conn: psycopg.Connection[Any], run_id: UUID, symbol_ids: Sequence[int]) -> dict[int, tuple[int, int, int]]:
        """symbol_id -> (null_required, invalid, null_optional)."""
        if not symbol_ids:
            return {}
        rows = conn.execute(ROW_PROBLEMS_SQL, (run_id, list(symbol_ids))).fetchall()
        return {int(r[0]): (int(r[1]), int(r[2]), int(r[3])) for r in rows}

    def fetch_duplicate_counts(self, conn: psycopg.Connection[Any], symbol_ids: Sequence[int]) -> dict[int, int]:
        if not symbol_ids:
            return {}
        rows = conn.execute(DUPLICATE_KEYS_SQL, (list(symbol_ids),)).fetchall()
        return {int(r[0]): int(r[1]) for r in rows}

    def fetch_dates_in_run_range(self, conn: psycopg.Connection[Any], run_id: UUID, symbol_ids: Sequence[int]) -> dict[int, list[date]]:
        if not symbol_ids:
            return {}
        rows = conn.execute(DATES_IN_RANGE_SQL, (run_id, list(symbol_ids))).fetchall()
        dates: dict[int, list[date]] = defaultdict(list)
        for symbol_id, trade_date in rows:
            dates[int(symbol_id)].append(trade_date)
        return dates

    def replace_results(self, conn: psycopg.Connection[Any], run_id: UUID, results: Sequence[CheckResult]) -> None:
        with conn.transaction():
            conn.execute(DELETE_RESULTS_SQL, (run_id,))
            with conn.cursor() as cur:
                cur.executemany(
                    INSERT_RESULT_SQL,
                    [(run_id, r.check_name, r.symbol_id, r.status.value, r.measured_value, r.warn_threshold, r.fail_threshold, r.message) for r in results],
                )

    def set_quality_status(self, conn: psycopg.Connection[Any], run_id: UUID, status: QualityStatus) -> None:
        conn.execute(SET_STATUS_SQL, (status.value, run_id))