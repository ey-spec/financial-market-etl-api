from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import psycopg

from etl.config import Settings
from etl.extract.repository import ExtractRepository, SymbolRunStatus
from etl.load.repository import LoadRepository, SymbolLoadCounts
from etl.logging_setup import get_stage_logger

MAX_ERROR_MESSAGE_LENGTH = 500


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class BatchLoadResult:
    run_id: UUID
    batch_no: int
    symbol_counts: dict[str, SymbolLoadCounts]

    @property
    def rows_loaded(self) -> int:
        return sum(counts.loaded for counts in self.symbol_counts.values())


def load_batch(
    conn: psycopg.Connection[Any],
    settings: Settings,
    run_id: UUID,
    batch_no: int,
    symbols: Sequence[str],
    *,
    repository: LoadRepository | None = None,
    extract_repository: ExtractRepository | None = None,
    now: Callable[[], datetime] = _utc_now,
) -> BatchLoadResult:
    """Upsert this batch's staged rows into analytics in ONE transaction (UC-10)."""
    if getattr(conn, "autocommit", True) is False:
        raise ValueError("Connection must have autocommit=True so the load controls its own transaction")

    repo = repository or LoadRepository()
    extract_repo = extract_repository or ExtractRepository()
    ordered_symbols = list(dict.fromkeys(symbols))

    # Read-only look at staging, outside the transaction. Only symbols that have staged rows are loaded.
    staged = repo.count_staged(conn, run_id, ordered_symbols)
    to_load = [symbol for symbol in ordered_symbols if symbol in staged]
    if not to_load:
        return BatchLoadResult(run_id=run_id, batch_no=batch_no, symbol_counts={})

    try:
        with conn.transaction():
            repo.upsert_dim_symbols(conn, _dim_symbol_records(settings, to_load))
            changed = repo.upsert_facts(conn, run_id, to_load)
            repo.advance_watermarks(conn, run_id, to_load)

            counts: dict[str, SymbolLoadCounts] = {}
            for symbol in to_load:
                staged_rows, recalculated = staged[symbol]
                inserted, updated = changed.get(symbol, (0, 0))
                unchanged = staged_rows - inserted - updated
                if unchanged < 0:
                    raise RuntimeError(f"Load counters for {symbol} are inconsistent: staged={staged_rows} inserted={inserted} updated={updated}")
                counts[symbol] = SymbolLoadCounts(inserted=inserted, updated=updated, unchanged=unchanged, recalculated=recalculated)
                repo.set_load_counters(conn, run_id, symbol, counts[symbol])
    except Exception as exc:
        # The transaction above is already rolled back: facts, watermark and counters are untouched.
        # Marking the symbols failed happens in a NEW transaction so it is not rolled back with the load.
        _mark_failed(conn, extract_repo, run_id, batch_no, to_load, exc, now)
        raise

    for symbol, symbol_counts in counts.items():
        get_stage_logger(__name__, run_id=str(run_id), stage="load", symbol=symbol).info(
            "Loaded %s: inserted=%d updated=%d unchanged=%d recalculated=%d",
            symbol,
            symbol_counts.inserted,
            symbol_counts.updated,
            symbol_counts.unchanged,
            symbol_counts.recalculated,
        )
    return BatchLoadResult(run_id=run_id, batch_no=batch_no, symbol_counts=counts)


def _dim_symbol_records(settings: Settings, symbols: Sequence[str]) -> list[tuple[str, str, str | None, str]]:
    records: list[tuple[str, str, str | None, str]] = []
    for symbol in symbols:
        exchange = settings.exchange_map[symbol]
        timezone_key = settings.schedule_map[exchange].timezone.key
        records.append((symbol, exchange, timezone_key, settings.provider_map[symbol]))
    return records


def _mark_failed(
    conn: psycopg.Connection[Any],
    extract_repo: ExtractRepository,
    run_id: UUID,
    batch_no: int,
    symbols: Sequence[str],
    error: Exception,
    now: Callable[[], datetime],
) -> None:
    message = str(error)[:MAX_ERROR_MESSAGE_LENGTH] or type(error).__name__
    for symbol in symbols:
        get_stage_logger(__name__, run_id=str(run_id), stage="load", symbol=symbol).error("Load failed for batch %d (%s)", batch_no, type(error).__name__)
        extract_repo.update_symbol_status(
            conn,
            run_id=run_id,
            symbol=symbol,
            status=SymbolRunStatus.FAILED,
            ended_at=now(),
            error_type=type(error).__name__,
            error_message=message,
        )