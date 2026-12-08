from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

import pandas as pd
import psycopg

PRICE_COLUMNS = ("open", "high", "low", "close", "adjusted_close")
LOOKBACK_COLUMNS = ("symbol", "trade_date", *PRICE_COLUMNS, "volume", "has_missing_values", "is_preliminary")
STAGING_COLUMNS = (
    "run_id", "symbol", "trade_date", "open", "high", "low", "close", "adjusted_close", "volume",
    "daily_return", "ma_short", "ma_long", "vol_avg_short", "vol_avg_long", "volatility_long",
    "cumulative_return", "rolling_high_long", "rolling_low_long", "has_missing_values", "is_preliminary", "row_origin",
)  # fmt: skip

# Decimal places of the target NUMERIC columns; metrics stay float64 until this last moment
SCALES = {
    **dict.fromkeys(PRICE_COLUMNS, 6),
    "daily_return": 8, "ma_short": 6, "ma_long": 6, "vol_avg_short": 2, "vol_avg_long": 2,
    "volatility_long": 8, "cumulative_return": 8, "rolling_high_long": 6, "rolling_low_long": 6,
}  # fmt: skip

FETCH_RAW_SQL = """
SELECT symbol, provider, fetched_at, has_preliminary_bar, payload
FROM raw.raw_responses
WHERE run_id = %s AND purpose = 'primary' AND symbol = ANY(%s)
ORDER BY symbol, fetched_at
"""
FETCH_ALL_RAW_SQL = """
SELECT symbol, provider, fetched_at, has_preliminary_bar, payload
FROM raw.raw_responses
WHERE purpose = 'primary' AND symbol = ANY(%s)
ORDER BY symbol, fetched_at
"""
FETCH_FOLLOWING_SQL = """
SELECT symbol, trade_date, open, high, low, close, adjusted_close, volume, has_missing_values, is_preliminary
FROM (
    SELECT s.symbol, f.*,
           b.max_rows,
           count(*) FILTER (WHERE f.trade_date > b.last_date)
               OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date) AS rows_after_last
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
    JOIN unnest(%s::text[], %s::date[], %s::date[], %s::int[]) AS b(symbol, first_date, last_date, max_rows) ON b.symbol = s.symbol
    WHERE f.trade_date > b.first_date
) ranked
WHERE max_rows < 0 OR rows_after_last <= max_rows
ORDER BY symbol, trade_date
"""

FETCH_LOOKBACK_SQL = """
SELECT symbol, trade_date, open, high, low, close, adjusted_close, volume, has_missing_values, is_preliminary
FROM (
    SELECT s.symbol, f.*, row_number() OVER (PARTITION BY f.symbol_id ORDER BY f.trade_date DESC) AS rn
    FROM analytics.fact_daily_prices f
    JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
    JOIN unnest(%s::text[], %s::date[]) AS b(symbol, before_date) ON b.symbol = s.symbol
    WHERE f.trade_date < b.before_date
) ranked
WHERE rn <= %s
ORDER BY symbol, trade_date
"""

FETCH_EXISTING_DATES_SQL = """
SELECT s.symbol, f.trade_date
FROM analytics.fact_daily_prices f
JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
JOIN unnest(%s::text[], %s::date[]) AS b(symbol, since_date) ON b.symbol = s.symbol
WHERE f.trade_date >= b.since_date
"""

FETCH_BASELINES_SQL = """
SELECT DISTINCT ON (s.symbol) s.symbol, f.trade_date, f.close
FROM analytics.fact_daily_prices f
JOIN analytics.dim_symbol s ON s.symbol_id = f.symbol_id
WHERE s.symbol = ANY(%s) AND f.trade_date >= %s
ORDER BY s.symbol, f.trade_date
"""

DELETE_STAGING_SQL = "DELETE FROM staging.stg_daily_prices WHERE run_id = %s AND symbol = ANY(%s)"

INSERT_STAGING_SQL = f"""
INSERT INTO staging.stg_daily_prices ({", ".join(STAGING_COLUMNS)})
VALUES ({", ".join(["%s"] * len(STAGING_COLUMNS))})
"""

SET_COUNTERS_SQL = """
UPDATE ops.pipeline_run_symbols
SET rows_rejected = %s, duplicates_removed = %s, updated_at = now()
WHERE run_id = %s AND symbol = %s
"""

SET_REPROCESS_SYMBOL_SQL = """
UPDATE ops.pipeline_run_symbols
SET rows_extracted = %s,
    status = COALESCE(%s, status),
    ended_at = CASE WHEN %s IS NOT NULL THEN now() ELSE ended_at END,
    updated_at = now()
WHERE run_id = %s AND symbol = %s
"""


@dataclass(frozen=True)
class RawPayload:
    symbol: str
    provider: str
    fetched_at: datetime
    has_preliminary_bar: bool
    payload: Any  # already decoded by psycopg (dict or list)


class TransformRepository:
    def fetch_raw_payloads(self, conn: psycopg.Connection[Any], run_id: UUID, symbols: Sequence[str]) -> list[RawPayload]:
        rows = conn.execute(FETCH_RAW_SQL, (run_id, list(symbols))).fetchall()
        return [RawPayload(str(r[0]), str(r[1]), r[2], bool(r[3]), r[4]) for r in rows]

    def fetch_all_raw_payloads(self, conn: psycopg.Connection[Any], symbols: Sequence[str]) -> list[RawPayload]:
        if not symbols:
            return []
        rows = conn.execute(FETCH_ALL_RAW_SQL, (list(symbols),)).fetchall()
        return [RawPayload(str(r[0]), str(r[1]), r[2], bool(r[3]), r[4]) for r in rows]

    def fetch_lookback(self, conn: psycopg.Connection[Any], before: Mapping[str, date], rows: int) -> pd.DataFrame:
        """Last `rows` loaded rows per symbol that are older than that symbol's earliest new date."""
        if not before:
            return _lookback_frame([])
        params = (list(before), list(before.values()), rows)
        return _lookback_frame(conn.execute(FETCH_LOOKBACK_SQL, params).fetchall())

    def fetch_following(
        self,
        conn: psycopg.Connection[Any],
        first_dates: Mapping[str, date],
        last_dates: Mapping[str, date],
        rows: int,
        *,
        unlimited_symbols: set[str] | frozenset[str] = frozenset(),
    ) -> pd.DataFrame:
        """Loaded rows after each symbol's earliest new date: all up to its latest new date, then the next `rows` ones (or all if baseline changed)."""
        if not first_dates:
            return _lookback_frame([])
        symbols = list(first_dates)
        limits = [-1 if s in unlimited_symbols else rows for s in symbols]
        params = (symbols, [first_dates[s] for s in symbols], [last_dates[s] for s in symbols], limits)
        return _lookback_frame(conn.execute(FETCH_FOLLOWING_SQL, params).fetchall())

    def fetch_existing_dates(self, conn: psycopg.Connection[Any], since: Mapping[str, date]) -> set[tuple[str, date]]:
        if not since:
            return set()
        rows = conn.execute(FETCH_EXISTING_DATES_SQL, (list(since), list(since.values()))).fetchall()
        return {(str(r[0]), r[1]) for r in rows}

    def fetch_baseline_closes(self, conn: psycopg.Connection[Any], symbols: Sequence[str], start_date: date) -> dict[str, tuple[date, float]]:
        if not symbols:
            return {}
        rows = conn.execute(FETCH_BASELINES_SQL, (list(symbols), start_date)).fetchall()
        return {str(r[0]): (r[1], float(r[2])) for r in rows}

    def replace_staging_rows(self, conn: psycopg.Connection[Any], run_id: UUID, symbols: Sequence[str], rows: pd.DataFrame) -> None:
        # Delete then insert in one transaction, so re-running a batch replaces its staging rows instead of colliding with them
        records = _staging_records(run_id, rows)
        with conn.transaction():
            conn.execute(DELETE_STAGING_SQL, (run_id, list(symbols)))
            if records:
                with conn.cursor() as cur:
                    cur.executemany(INSERT_STAGING_SQL, records)

    def set_transform_counters(self, conn: psycopg.Connection[Any], run_id: UUID, symbol: str, *, rows_rejected: int, duplicates_removed: int) -> None:
        # SET, not increment: re-running the stage must not double count
        with conn.transaction():
            conn.execute(SET_COUNTERS_SQL, (rows_rejected, duplicates_removed, run_id, symbol))

    def set_reprocess_outcome(
        self,
        conn: psycopg.Connection[Any],
        run_id: UUID,
        symbol: str,
        *,
        rows_extracted: int,
        status: str | None = None,
    ) -> None:
        with conn.transaction():
            conn.execute(SET_REPROCESS_SYMBOL_SQL, (rows_extracted, status, status, run_id, symbol))


def _lookback_frame(rows: Sequence[Sequence[Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(list(rows), columns=list(LOOKBACK_COLUMNS))
    # NUMERIC comes back as Decimal; the metrics are float64
    return frame.astype({**dict.fromkeys(PRICE_COLUMNS, "float64"), "volume": "Int64", "has_missing_values": "bool", "is_preliminary": "bool"})


def _staging_records(run_id: UUID, rows: pd.DataFrame) -> list[tuple[Any, ...]]:
    if rows.empty:
        return []
    # run_id is not a DataFrame column: it is the same for every row, so it is added to each record below
    prepared = rows.round(SCALES)[list(STAGING_COLUMNS[1:])]
    # NaN would be written as the number 'NaN'; it has to reach the database as NULL
    prepared = prepared.astype(object).where(prepared.notna(), None)
    return [(run_id, *row) for row in prepared.itertuples(index=False, name=None)]