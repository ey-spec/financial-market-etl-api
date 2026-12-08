from typing import Any
from uuid import UUID

import psycopg

from etl.config import Settings
from etl.logging_setup import get_stage_logger
from etl.quality.checks import (
    CheckResult,
    QualityStatus,
    count_check,
    evaluate_status,
    missing_trading_days,
    overall_status,
)
from etl.quality.repository import LoadedSymbol, QualityRepository


def run_quality_checks(
    conn: psycopg.Connection[Any],
    settings: Settings,
    run_id: UUID,
    *,
    repository: QualityRepository | None = None,
) -> QualityStatus:
    """UC-11: read-only checks on what this run loaded. Stores results and sets quality_status."""
    repo = repository or QualityRepository()
    log = get_stage_logger(__name__, run_id=str(run_id), stage="quality")

    symbols = repo.fetch_loaded_symbols(conn, run_id)
    if not symbols:
        repo.set_quality_status(conn, run_id, QualityStatus.SKIPPED)
        log.info("Nothing was loaded, quality checks skipped")
        return QualityStatus.SKIPPED

    ids = [s.symbol_id for s in symbols if s.symbol_id is not None]
    problems = repo.fetch_row_problems(conn, run_id, ids)
    duplicates = repo.fetch_duplicate_counts(conn, ids)
    dates = repo.fetch_dates_in_run_range(conn, run_id, ids)

    results: list[CheckResult] = []
    for sym in symbols:
        problem_row = problems.get(sym.symbol_id, (0, 0, 0)) if sym.symbol_id is not None else (0, 0, 0)
        null_required, invalid = problem_row[0], problem_row[1]
        null_optional = problem_row[2] if len(problem_row) > 2 else 0
        dup_count = duplicates.get(sym.symbol_id, 0) if sym.symbol_id is not None else 0
        sym_dates = dates.get(sym.symbol_id, []) if sym.symbol_id is not None else []
        results.append(count_check("null_required", sym.symbol_id, null_required, f"{sym.symbol}: rows with a null required column"))
        results.append(
            CheckResult(
                "null_optional",
                QualityStatus.WARN if null_optional > 0 else QualityStatus.PASS,
                null_optional,
                0,
                1,
                f"{sym.symbol}: rows with null optional OHLCV fields",
                sym.symbol_id,
            )
        )
        results.append(count_check("invalid_values", sym.symbol_id, invalid, f"{sym.symbol}: rows with price <= 0, volume < 0 or high < low"))
        results.append(count_check("duplicate_keys", sym.symbol_id, dup_count, f"{sym.symbol}: repeated (symbol, trade_date) keys"))
        results.append(_invalid_rate_check(settings, sym))
        results.append(_missing_days_check(settings, sym, sym_dates))
        results.append(_row_balance_check(sym))

    final = overall_status(results)
    repo.replace_results(conn, run_id, results)
    repo.set_quality_status(conn, run_id, final)

    counts = {s: sum(r.status is s for r in results) for s in (QualityStatus.PASS, QualityStatus.WARN, QualityStatus.FAIL)}
    log.info("Quality %s: pass=%d warn=%d fail=%d", final.value, counts[QualityStatus.PASS], counts[QualityStatus.WARN], counts[QualityStatus.FAIL])
    return final


def _invalid_rate_check(settings: Settings, sym: LoadedSymbol) -> CheckResult:
    rate = sym.rows_rejected / sym.rows_extracted if sym.rows_extracted else 0.0
    warn, fail = settings.quality_invalid_rate_warn, settings.quality_invalid_rate_fail
    return CheckResult("invalid_rate", evaluate_status(rate, warn, fail), rate, warn, fail,
                       f"{sym.symbol}: {sym.rows_rejected} of {sym.rows_extracted} rows rejected", sym.symbol_id)


def _missing_days_check(settings: Settings, sym: LoadedSymbol, actual_dates: list[Any]) -> CheckResult:
    trading_days = settings.trading_days_map[settings.exchange_map[sym.symbol]]
    expected, missing = missing_trading_days(actual_dates, trading_days)
    rate = missing / expected if expected else 0.0
    warn, fail = settings.quality_missing_days_warn, settings.quality_missing_days_fail
    return CheckResult("missing_days", evaluate_status(rate, warn, fail), rate, warn, fail,
                       f"{sym.symbol}: {missing} of {expected} expected trading days missing (holidays count as missing)", sym.symbol_id)


def _row_balance_check(sym: LoadedSymbol) -> CheckResult:
    # extracted - rejected - duplicates rows must all reach the fact table (recalculated rows can add more, never fewer)
    expected = sym.rows_extracted - sym.rows_rejected - sym.duplicates_removed
    lost = max(expected - sym.rows_accounted, 0)
    return count_check("row_balance", sym.symbol_id, lost, f"{sym.symbol}: expected at least {expected} rows loaded, accounted {sym.rows_accounted}")