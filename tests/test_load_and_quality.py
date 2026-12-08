from contextlib import AbstractContextManager, nullcontext
from datetime import date
from typing import Any, cast
from uuid import uuid4

import psycopg
import pytest

from etl.config import Settings
from etl.extract.repository import ExtractRepository, SymbolRunStatus
from etl.load.repository import LoadRepository, SymbolLoadCounts
from etl.load.service import load_batch
from etl.quality.checks import QualityStatus, evaluate_status, missing_trading_days, overall_status
from etl.quality.repository import LoadedSymbol, QualityRepository
from etl.quality.service import run_quality_checks


class _TxConn:
    autocommit = True

    def transaction(self) -> AbstractContextManager[None]:
        return nullcontext()


class _FakeLoadRepo(LoadRepository):
    def __init__(self, staged: dict[str, tuple[int, int]], changed: dict[str, tuple[int, int]], *, fail_on_facts: bool = False) -> None:
        self._staged = staged
        self._changed = changed
        self._fail_on_facts = fail_on_facts
        self.counters: dict[str, SymbolLoadCounts] = {}
        self.watermarks_advanced = False

    def count_staged(self, conn: Any, run_id: Any, symbols: Any) -> dict[str, tuple[int, int]]:
        return {s: v for s, v in self._staged.items() if s in symbols}

    def upsert_dim_symbols(self, conn: Any, records: Any) -> None:
        pass

    def upsert_facts(self, conn: Any, run_id: Any, symbols: Any) -> dict[str, tuple[int, int]]:
        if self._fail_on_facts:
            raise RuntimeError("DB failure during upsert")
        return {s: v for s, v in self._changed.items() if s in symbols}

    def advance_watermarks(self, conn: Any, run_id: Any, symbols: Any) -> None:
        self.watermarks_advanced = True

    def set_load_counters(self, conn: Any, run_id: Any, symbol: str, counts: SymbolLoadCounts) -> None:
        self.counters[symbol] = counts


class _FakeExtRepo(ExtractRepository):
    def __init__(self) -> None:
        self.failed_symbols: list[tuple[str, SymbolRunStatus, str | None]] = []

    def update_symbol_status(self, conn: Any, *, symbol: str, status: SymbolRunStatus, error_type: str | None = None, **kwargs: Any) -> None:
        self.failed_symbols.append((symbol, status, error_type))


def test_load_batch_computes_idempotent_counters_and_marks_failed_on_error() -> None:
    settings = Settings(_env_file=None)
    conn = cast(psycopg.Connection[Any], _TxConn())
    repo = _FakeLoadRepo(staged={"AAPL": (10, 2)}, changed={"AAPL": (7, 1)})
    ext_repo = _FakeExtRepo()

    res = load_batch(conn, settings, uuid4(), 1, ["AAPL"], repository=repo, extract_repository=ext_repo)
    assert res.rows_loaded == 8
    assert repo.watermarks_advanced is True
    assert repo.counters["AAPL"] == SymbolLoadCounts(inserted=7, updated=1, unchanged=2, recalculated=2)

    failing_repo = _FakeLoadRepo(staged={"AAPL": (5, 0)}, changed={}, fail_on_facts=True)
    with pytest.raises(RuntimeError, match="DB failure"):
        load_batch(conn, settings, uuid4(), 1, ["AAPL"], repository=failing_repo, extract_repository=ext_repo)
    assert failing_repo.watermarks_advanced is False
    assert ext_repo.failed_symbols == [("AAPL", SymbolRunStatus.FAILED, "RuntimeError")]


def test_quality_thresholds_and_missing_trading_days() -> None:
    assert evaluate_status(0.0, 0.0, 0.0) is QualityStatus.PASS  # clean 0 never fails
    assert evaluate_status(0.006, 0.005, 0.01) is QualityStatus.WARN
    assert evaluate_status(0.01, 0.005, 0.01) is QualityStatus.FAIL

    # Friday 2024-06-07 to Tuesday 2024-06-11 (MON-FRI): expected Fri, Mon, Tue = 3; missing Mon = 1
    expected, missing = missing_trading_days([date(2024, 6, 7), date(2024, 6, 11)], {0, 1, 2, 3, 4})
    assert (expected, missing) == (3, 1)


class _QualityRepo(QualityRepository):
    def __init__(self, symbols: list[LoadedSymbol], dates: dict[int, list[date]]) -> None:
        self._symbols = symbols
        self._dates = dates
        self.status: QualityStatus | None = None
        self.results: list[Any] = []

    def fetch_loaded_symbols(self, conn: Any, run_id: Any) -> list[LoadedSymbol]:
        return self._symbols

    def fetch_row_problems(self, conn: Any, run_id: Any, symbol_ids: Any) -> dict[int, tuple[int, int, int]]:
        return {sid: (0, 0, 0) for sid in symbol_ids}

    def fetch_duplicate_counts(self, conn: Any, symbol_ids: Any) -> dict[int, int]:
        return {sid: 0 for sid in symbol_ids}

    def fetch_dates_in_run_range(self, conn: Any, run_id: Any, symbol_ids: Any) -> dict[int, list[date]]:
        return self._dates

    def replace_results(self, conn: Any, run_id: Any, results: Any) -> None:
        self.results = list(results)

    def set_quality_status(self, conn: Any, run_id: Any, status: QualityStatus) -> None:
        self.status = status


def test_run_quality_checks_skipped_pass_and_fail() -> None:
    settings = Settings(_env_file=None)
    conn = cast(psycopg.Connection[Any], _TxConn())

    empty_repo = _QualityRepo([], {})
    assert run_quality_checks(conn, settings, uuid4(), repository=empty_repo) is QualityStatus.SKIPPED

    pass_repo = _QualityRepo(
        [LoadedSymbol(1, "AAPL", rows_extracted=2, rows_rejected=0, duplicates_removed=0, rows_accounted=2)],
        {1: [date(2024, 6, 10), date(2024, 6, 11)]},
    )
    assert run_quality_checks(conn, settings, uuid4(), repository=pass_repo) is QualityStatus.PASS
    assert overall_status(pass_repo.results) is QualityStatus.PASS

    fail_repo = _QualityRepo(
        [LoadedSymbol(1, "AAPL", rows_extracted=10, rows_rejected=0, duplicates_removed=0, rows_accounted=8)],
        {1: [date(2024, 6, 10), date(2024, 6, 11)]},
    )
    assert run_quality_checks(conn, settings, uuid4(), repository=fail_repo) is QualityStatus.FAIL
    row_balance = next(r for r in fail_repo.results if r.check_name == "row_balance")
    assert row_balance.measured_value == 2
