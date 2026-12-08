from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

# Columns copied from staging to the fact table. The key (symbol_id, trade_date) and run_id are handled separately.
VALUE_COLUMNS = (
    "open", "high", "low", "close", "adjusted_close", "volume",
    "daily_return", "ma_short", "ma_long", "vol_avg_short", "vol_avg_long", "volatility_long",
    "cumulative_return", "rolling_high_long", "rolling_low_long", "has_missing_values", "is_preliminary",
)  # fmt: skip

_INSERT_COLUMNS = ", ".join(["symbol_id", "trade_date", *VALUE_COLUMNS, "run_id"])
_SELECT_COLUMNS = ", ".join(["d.symbol_id", "st.trade_date", *(f"st.{c}" for c in VALUE_COLUMNS), "st.run_id"])
_SET_COLUMNS = ", ".join([*(f"{c} = EXCLUDED.{c}" for c in VALUE_COLUMNS), "run_id = EXCLUDED.run_id", "updated_at = now()"])
_OLD_VALUES = ", ".join(f"f.{c}" for c in VALUE_COLUMNS)
_NEW_VALUES = ", ".join(f"EXCLUDED.{c}" for c in VALUE_COLUMNS)

UPSERT_DIM_SYMBOL_SQL = """
INSERT INTO analytics.dim_symbol AS d (symbol, exchange, exchange_timezone, primary_provider)
VALUES (%s, %s, %s, %s)
ON CONFLICT (symbol) DO UPDATE
SET exchange = EXCLUDED.exchange,
    exchange_timezone = EXCLUDED.exchange_timezone,
    primary_provider = EXCLUDED.primary_provider,
    updated_at = now()
WHERE (d.exchange, d.exchange_timezone, d.primary_provider)
      IS DISTINCT FROM (EXCLUDED.exchange, EXCLUDED.exchange_timezone, EXCLUDED.primary_provider)
"""

# xmax = 0 is true only for a row that was just inserted, so it tells inserts apart from updates.
# Rows whose values did not change are skipped by the WHERE clause, so they are neither updated nor returned.
UPSERT_FACTS_SQL = f"""
WITH upserted AS (
    INSERT INTO analytics.fact_daily_prices AS f ({_INSERT_COLUMNS})
    SELECT {_SELECT_COLUMNS}
    FROM staging.stg_daily_prices st
    JOIN analytics.dim_symbol d ON d.symbol = st.symbol
    WHERE st.run_id = %s AND st.symbol = ANY(%s)
    ON CONFLICT (symbol_id, trade_date) DO UPDATE
    SET {_SET_COLUMNS}
    WHERE ({_OLD_VALUES}) IS DISTINCT FROM ({_NEW_VALUES})
    RETURNING f.symbol_id, (xmax = 0) AS was_inserted
)
SELECT s.symbol,
       count(*) FILTER (WHERE u.was_inserted)     AS inserted,
       count(*) FILTER (WHERE NOT u.was_inserted) AS updated
FROM upserted u
JOIN analytics.dim_symbol s ON s.symbol_id = u.symbol_id
GROUP BY s.symbol
"""

COUNT_STAGED_SQL = """
SELECT symbol,
       count(*)                                         AS staged,
       count(*) FILTER (WHERE row_origin = 'recalculated') AS recalculated
FROM staging.stg_daily_prices
WHERE run_id = %s AND symbol = ANY(%s)
GROUP BY symbol
"""

# Only finished bars move the watermark, and it never moves backward.
ADVANCE_WATERMARK_SQL = """
INSERT INTO ops.symbol_watermark AS w (symbol_id, last_loaded_date, run_id)
SELECT d.symbol_id, max(st.trade_date), %s
FROM staging.stg_daily_prices st
JOIN analytics.dim_symbol d ON d.symbol = st.symbol
WHERE st.run_id = %s AND st.symbol = ANY(%s) AND NOT st.is_preliminary
GROUP BY d.symbol_id
ON CONFLICT (symbol_id) DO UPDATE
SET last_loaded_date = GREATEST(w.last_loaded_date, EXCLUDED.last_loaded_date),
    run_id = EXCLUDED.run_id,
    updated_at = now()
WHERE EXCLUDED.last_loaded_date > w.last_loaded_date
"""

SET_LOAD_COUNTERS_SQL = """
UPDATE ops.pipeline_run_symbols
SET rows_inserted = %s,
    rows_updated = %s,
    rows_unchanged = %s,
    rows_loaded = %s,
    rows_recalculated = %s,
    status = CASE WHEN status = 'pending' THEN 'success' ELSE status END,
    ended_at = COALESCE(ended_at, now()),
    updated_at = now()
WHERE run_id = %s AND symbol = %s
"""


@dataclass(frozen=True)
class SymbolLoadCounts:
    inserted: int
    updated: int
    unchanged: int
    recalculated: int

    @property
    def loaded(self) -> int:
        return self.inserted + self.updated


class LoadRepository:
    def upsert_dim_symbols(self, conn: psycopg.Connection[Any], records: Sequence[tuple[str, str, str | None, str]]) -> None:
        """Create or refresh one dim_symbol row per (symbol, exchange, exchange_timezone, primary_provider)."""
        if not records:
            return
        with conn.cursor() as cur:
            cur.executemany(UPSERT_DIM_SYMBOL_SQL, records)

    def count_staged(self, conn: psycopg.Connection[Any], run_id: UUID, symbols: Sequence[str]) -> dict[str, tuple[int, int]]:
        """Return symbol -> (staged rows, recalculated rows) for this run."""
        rows = conn.execute(COUNT_STAGED_SQL, (run_id, list(symbols))).fetchall()
        return {str(r[0]): (int(r[1]), int(r[2])) for r in rows}

    def upsert_facts(self, conn: psycopg.Connection[Any], run_id: UUID, symbols: Sequence[str]) -> dict[str, tuple[int, int]]:
        """Upsert staged rows into the fact table and return symbol -> (inserted, updated)."""
        rows = conn.execute(UPSERT_FACTS_SQL, (run_id, list(symbols))).fetchall()
        return {str(r[0]): (int(r[1]), int(r[2])) for r in rows}

    def advance_watermarks(self, conn: psycopg.Connection[Any], run_id: UUID, symbols: Sequence[str]) -> None:
        conn.execute(ADVANCE_WATERMARK_SQL, (run_id, run_id, list(symbols)))

    def set_load_counters(self, conn: psycopg.Connection[Any], run_id: UUID, symbol: str, counts: SymbolLoadCounts) -> None:
        result = conn.execute(
            SET_LOAD_COUNTERS_SQL,
            (counts.inserted, counts.updated, counts.unchanged, counts.loaded, counts.recalculated, run_id, symbol),
        )
        if result.rowcount != 1:
            raise RuntimeError(f"set_load_counters expected to update one pipeline_run_symbols row for run {run_id} symbol {symbol}, updated {result.rowcount}")