from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

import pandas as pd
import psycopg

from etl.config import Settings
from etl.logging_setup import get_stage_logger
from etl.transform.cleaning import clean_bars
from etl.transform.metrics import compute_metrics
from etl.transform.parsers import ParserRegistry
from etl.transform.repository import RawPayload, TransformRepository


@dataclass(frozen=True)
class SymbolTransformResult:
    rows_parsed: int
    rows_staged: int
    rows_rejected: int
    duplicates_removed: int


@dataclass(frozen=True)
class BatchTransformResult:
    run_id: UUID
    batch_no: int
    rows_staged: int
    symbol_results: dict[str, SymbolTransformResult]


def transform_batch(
    conn: psycopg.Connection[Any],
    settings: Settings,
    run_id: UUID,
    batch_no: int,
    symbols: Sequence[str],
    *,
    reprocess: bool = False,
    source_run_id: UUID | None = None,
    date_range: tuple[date, date] | None = None,
    parsers: ParserRegistry | None = None,
    repository: TransformRepository | None = None,
) -> BatchTransformResult:
    ordered_symbols = list(dict.fromkeys(symbols))
    registry = parsers or ParserRegistry.default()
    repo = repository or TransformRepository()

    # 1. Read: only validated raw responses (never in-memory API data)
    if reprocess:
        if source_run_id is not None:
            payloads = repo.fetch_raw_payloads(conn, source_run_id, ordered_symbols)
        else:
            payloads = repo.fetch_all_raw_payloads(conn, ordered_symbols)
    else:
        payloads = repo.fetch_raw_payloads(conn, run_id, ordered_symbols)
    parsed_by_symbol = _parse_payloads(payloads, registry, date_range=date_range if reprocess else None)

    # 2. Clean each symbol, so the counters stay per symbol
    cleaned: dict[str, pd.DataFrame] = {}
    results: dict[str, tuple[int, int, int]] = {}  # symbol -> (rows_parsed, rejected, duplicates)
    for symbol, frames in parsed_by_symbol.items():
        parsed = pd.concat(frames, ignore_index=True)
        if parsed.empty:
            continue
        outcome = clean_bars(parsed)
        cleaned[symbol] = outcome.rows
        results[symbol] = (len(parsed), outcome.rows_rejected, outcome.duplicates_removed)

    new_rows = _concat_non_empty(list(cleaned.values()))
    staged = _compute_staged_rows(conn, settings, repo, ordered_symbols, new_rows)

    # 3. Write: staging rows first, then the counters
    repo.replace_staging_rows(conn, run_id, ordered_symbols, staged)

    symbol_results: dict[str, SymbolTransformResult] = {}
    for symbol in ordered_symbols:
        rows_parsed, rows_rejected, duplicates_removed = results.get(symbol, (0, 0, 0))
        staged_count = int((staged["symbol"] == symbol).sum()) if not staged.empty else 0
        if symbol in results:
            repo.set_transform_counters(conn, run_id, symbol, rows_rejected=rows_rejected, duplicates_removed=duplicates_removed)
        if reprocess:
            if rows_parsed == 0:
                repo.set_reprocess_outcome(conn, run_id, symbol, rows_extracted=0, status="no_new_data")
            elif staged_count == 0:
                repo.set_reprocess_outcome(conn, run_id, symbol, rows_extracted=rows_parsed, status="success")
            else:
                repo.set_reprocess_outcome(conn, run_id, symbol, rows_extracted=rows_parsed, status=None)
        if symbol in results or reprocess:
            symbol_results[symbol] = SymbolTransformResult(rows_parsed, staged_count, rows_rejected, duplicates_removed)
            get_stage_logger(__name__, run_id=str(run_id), stage="transform", symbol=symbol).info(
                "Transformed %s: parsed=%d staged=%d rejected=%d duplicates=%d", symbol, rows_parsed, staged_count, rows_rejected, duplicates_removed
            )

    return BatchTransformResult(run_id=run_id, batch_no=batch_no, rows_staged=len(staged), symbol_results=symbol_results)


def _parse_payloads(
    payloads: Sequence[RawPayload],
    registry: ParserRegistry,
    *,
    date_range: tuple[date, date] | None = None,
) -> dict[str, list[pd.DataFrame]]:
    parsed_by_symbol: dict[str, list[pd.DataFrame]] = defaultdict(list)
    for item in payloads:
        frame = registry.for_provider(item.provider).parse(item.symbol, item.payload)
        frame["fetched_at"] = item.fetched_at
        frame["is_preliminary"] = _preliminary_flags(frame, item.has_preliminary_bar)
        if date_range is not None and not frame.empty:
            start_d, end_d = date_range
            frame = frame[(frame["trade_date"] >= start_d) & (frame["trade_date"] <= end_d)].copy()
        if not frame.empty:
            parsed_by_symbol[item.symbol].append(frame)
    return parsed_by_symbol


def _preliminary_flags(frame: pd.DataFrame, has_preliminary_bar: bool) -> pd.Series:
    # Defined per response: only its latest trade date can be the unfinished bar
    if not has_preliminary_bar or frame.empty:
        return pd.Series(False, index=frame.index)
    flags: pd.Series = frame["trade_date"] == frame["trade_date"].max()
    return flags


def _compute_staged_rows(
    conn: psycopg.Connection[Any],
    settings: Settings,
    repo: TransformRepository,
    symbols: Sequence[str],
    new_rows: pd.DataFrame,
) -> pd.DataFrame:
    if new_rows.empty:
        return new_rows.assign(row_origin=pd.Series(dtype="object"))

    earliest_new: dict[str, date] = {str(symbol): first for symbol, first in new_rows.groupby("symbol")["trade_date"].min().items()}
    latest_new: dict[str, date] = {str(symbol): last for symbol, last in new_rows.groupby("symbol")["trade_date"].max().items()}
    existing = repo.fetch_existing_dates(conn, earliest_new)
    lookback = repo.fetch_lookback(conn, earliest_new, settings.lookback_rows)
    db_baselines = repo.fetch_baseline_closes(conn, symbols, settings.start_date)

    # Keep the DB baseline only when its date is strictly earlier than any new/revised row >= start_date.
    # Otherwise an out-of-order backfill or baseline revision updates the baseline and recalculates all following rows.
    after_start = new_rows[new_rows["trade_date"] >= settings.start_date]
    frame_earliest_date: dict[str, date] = {
        str(sym): dt for sym, dt in after_start.groupby("symbol")["trade_date"].min().items()
    }
    effective_baselines: dict[str, float] = {}
    baseline_changed: set[str] = set()
    for sym, (db_date, db_close) in db_baselines.items():
        new_date = frame_earliest_date.get(sym)
        if new_date is not None and new_date <= db_date:
            baseline_changed.add(sym)
        else:
            effective_baselines[sym] = db_close

    following = repo.fetch_following(conn, earliest_new, latest_new, settings.lookback_rows, unlimited_symbols=baseline_changed)

    # A date that is already loaded is a revision of that row; anything else is new
    is_existing = [(s, d) in existing for s, d in zip(new_rows["symbol"], new_rows["trade_date"], strict=True)]
    new_rows = new_rows.assign(row_origin=["recalculated" if flag else "new" for flag in is_existing])

    # Loaded rows after the new ones keep stale metrics, so they are staged again; rows already in this batch are not repeated
    new_keys = set(zip(new_rows["symbol"], new_rows["trade_date"], strict=True))
    already_staged = pd.Series([(s, d) in new_keys for s, d in zip(following["symbol"], following["trade_date"], strict=True)], index=following.index, dtype=bool)
    following = following[~already_staged].assign(row_origin="recalculated")

    # Lookback rows only feed the rolling windows; with no row_origin they are dropped again below
    parts = [lookback.assign(row_origin=None), new_rows, following]
    combined = pd.concat([part for part in parts if not part.empty], ignore_index=True)

    with_metrics = compute_metrics(
        combined,
        short=settings.metric_window_short,
        long=settings.metric_window_long,
        start_date=settings.start_date,
        baseline_closes=effective_baselines,
    )
    return with_metrics[with_metrics["row_origin"].notna()].reset_index(drop=True)


def _concat_non_empty(frames: list[pd.DataFrame]) -> pd.DataFrame:
    non_empty = [f for f in frames if not f.empty]
    return pd.concat(non_empty, ignore_index=True) if non_empty else pd.DataFrame()