import ast
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import pandas as pd
import psycopg

from etl.config import Settings
from etl.extract.base import MarketDataProvider, RawResponse
from etl.extract.rate_limit import ProviderRateLimiters, RollingRateLimiter
from etl.extract.repository import ExtractRepository, SymbolRunStatus
from etl.extract.service import extract_batch
from etl.payloads.base import ValidationOutcome
from etl.pipeline.run import finalize_run
from etl.quality.repository import LoadedSymbol, QualityRepository
from etl.quality.service import QualityStatus, run_quality_checks
from etl.transform.cleaning import clean_bars
from etl.transform.parsers import TwelveDataParser
from etl.transform.repository import RawPayload, TransformRepository
from etl.transform.service import transform_batch


def test_dag_partial_does_not_pass_reserved_run_id() -> None:
    dag_path = Path(__file__).resolve().parent.parent / "dags" / "market_data_pipeline.py"
    tree = ast.parse(dag_path.read_text(encoding="utf-8"))
    partial_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "partial"
    ]
    assert partial_calls, "Expected at least one .partial(...) call in DAG"
    for call in partial_calls:
        kw_names = {kw.arg for kw in call.keywords}
        assert "run_id" not in kw_names


def test_rate_limiter_evicts_exact_window_boundary_without_spinning() -> None:
    now = 100.0
    sleeps: list[float] = []

    def monotonic() -> float:
        return now

    def sleep(seconds: float) -> None:
        nonlocal now
        sleeps.append(seconds)
        now += seconds

    limiter = RollingRateLimiter(max_calls=1, window_seconds=60.0, monotonic=monotonic, sleep=sleep)
    assert limiter.acquire() == 0.0
    now = 160.0  # exact boundary: t0 + window == now
    assert limiter.acquire() == 0.0
    assert sleeps == []


class _FakeExtractRepo(ExtractRepository):
    def __init__(self) -> None:
        self.statuses: dict[str, SymbolRunStatus] = {}
        self.raw_count = 0

    def reset_batch(self, conn: Any, **kwargs: Any) -> None:
        pass

    def fetch_watermarks(self, conn: Any, symbols: Any) -> dict[str, date]:
        return {}

    def insert_landing_response(self, conn: Any, **kwargs: Any) -> Any:
        return uuid4()

    def update_landing_validation(self, conn: Any, *, landing_id: Any, outcome: ValidationOutcome, failure_reason: str | None = None) -> None:
        pass

    def insert_raw_response(self, conn: Any, **kwargs: Any) -> None:
        self.raw_count += 1

    def insert_quarantine_response(self, conn: Any, **kwargs: Any) -> None:
        pass

    def update_symbol_status(self, conn: Any, *, symbol: str, status: SymbolRunStatus, **kwargs: Any) -> None:
        self.statuses[symbol] = status


class _DummyConn:
    autocommit = True

    def __init__(self, credit_script: list[bool] | None = None) -> None:
        self._credits = list(credit_script) if credit_script is not None else [True] * 20
        self.executed: list[tuple[str, tuple[Any, ...]]] = []

    def transaction(self) -> AbstractContextManager[None]:
        return nullcontext()

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        self.executed.append((sql, params))
        if "ops.api_usage" in sql:
            allowed = self._credits.pop(0) if self._credits else False

            class _Cur:
                def fetchone(self) -> tuple[int] | None:
                    return (1,) if allowed else None

            return _Cur()

        class _EmptyCur:
            rowcount = 1

            def fetchone(self) -> Any:
                return None

            def fetchall(self) -> list[Any]:
                return []

        return _EmptyCur()


class _ScriptedProvider(MarketDataProvider):
    def __init__(self, responses: list[RawResponse]) -> None:
        self._responses = list(responses)

    def fetch_daily_prices(self, symbol: str, start_date: date, end_date: date) -> RawResponse:
        return self._responses.pop(0)


def _ok_body(symbol: str, dt: str = "2024-01-02") -> str:
    return (
        '{"meta":{"symbol":"'
        + symbol
        + '"},"values":[{"datetime":"'
        + dt
        + '","open":"10","high":"11","low":"9","close":"10.5","volume":"100"}],"status":"ok"}'
    )


def test_extract_batch_skips_pause_when_pause_after_batch_false_or_budget_exhausted() -> None:
    settings = Settings(_env_file=None)
    limiters = ProviderRateLimiters.from_configs(settings.providers, sleep=lambda _: None)
    sleeps: list[float] = []
    now = datetime(2024, 1, 10, 22, 0, tzinfo=UTC)

    provider = _ScriptedProvider([RawResponse("twelvedata", "AAPL", "/time_series", {}, 200, _ok_body("AAPL"), now)])
    conn = _DummyConn()
    repo = _FakeExtractRepo()

    res = extract_batch(
        cast(psycopg.Connection[Any], conn),
        settings,
        {"twelvedata": provider},
        limiters,
        uuid4(),
        1,
        ["AAPL"],
        date_range=(date(2024, 1, 2), date(2024, 1, 2)),
        pause_after_batch=False,
        repository=repo,
        now=lambda: now,
        sleep=sleeps.append,
    )
    assert res.raw_symbols == ("AAPL",)
    assert sleeps == []

    # Now exhaust budget on second symbol -> no 60s sleep at end
    provider2 = _ScriptedProvider([RawResponse("twelvedata", "AAPL", "/time_series", {}, 200, _ok_body("AAPL"), now)])
    conn2 = _DummyConn(credit_script=[True, False])
    repo2 = _FakeExtractRepo()
    res2 = extract_batch(
        cast(psycopg.Connection[Any], conn2),
        settings,
        {"twelvedata": provider2},
        limiters,
        uuid4(),
        1,
        ["AAPL", "MSFT"],
        date_range=(date(2024, 1, 2), date(2024, 1, 2)),
        pause_after_batch=True,
        repository=repo2,
        now=lambda: now,
        sleep=sleeps.append,
    )
    assert res2.symbol_statuses["MSFT"] is SymbolRunStatus.DEFERRED
    assert sleeps == []


def test_extract_batch_records_raw_symbols_on_partial_multi_chunk_failure() -> None:
    settings = Settings(_env_file=None)
    limiters = ProviderRateLimiters.from_configs(settings.providers, sleep=lambda _: None)
    now = datetime(2024, 1, 10, 22, 0, tzinfo=UTC)

    # 6000 days -> 2 chunks; chunk 1 succeeds, chunk 2 returns 404
    provider = _ScriptedProvider(
        [
            RawResponse("twelvedata", "AAPL", "/time_series", {}, 200, _ok_body("AAPL", "2010-01-04"), now),
            RawResponse("twelvedata", "AAPL", "/time_series", {}, 404, '{"code":404,"message":"not found","status":"error"}', now),
        ]
    )
    conn = _DummyConn()
    repo = _FakeExtractRepo()
    res = extract_batch(
        cast(psycopg.Connection[Any], conn),
        settings,
        {"twelvedata": provider},
        limiters,
        uuid4(),
        1,
        ["AAPL"],
        date_range=(date(2010, 1, 1), date(2026, 6, 1)),
        pause_after_batch=False,
        repository=repo,
        now=lambda: now,
        sleep=lambda _: None,
    )
    assert res.symbol_statuses["AAPL"] is SymbolRunStatus.FAILED
    assert res.raw_symbols == ("AAPL",)


def test_fractional_volume_is_rejected_without_crashing_parser() -> None:
    payload = {
        "values": [
            {"datetime": "2024-01-02", "open": "10", "high": "11", "low": "9", "close": "10.5", "volume": "100.5"},
            {"datetime": "2024-01-03", "open": "10", "high": "11", "low": "9", "close": "11.0", "volume": "200"},
            {"datetime": "2024-01-04", "open": "10", "high": "11", "low": "9", "close": "11.5", "volume": None},
        ]
    }
    parsed = TwelveDataParser().parse("AAPL", payload)
    parsed["fetched_at"] = datetime(2024, 1, 5, tzinfo=UTC)
    parsed["is_preliminary"] = False

    cleaned = clean_bars(parsed)
    assert cleaned.rows_rejected == 1
    assert list(cleaned.rows["trade_date"]) == [date(2024, 1, 3), date(2024, 1, 4)]
    assert str(cleaned.rows["volume"].dtype) == "Int64"
    assert cleaned.rows.loc[0, "volume"] == 200
    assert pd.isna(cleaned.rows.loc[1, "volume"])
    assert bool(cleaned.rows.loc[1, "has_missing_values"]) is True


class _FakeTransformRepo(TransformRepository):
    def __init__(self, payloads: list[RawPayload], db_baselines: dict[str, tuple[date, float]], following: pd.DataFrame) -> None:
        self._payloads = payloads
        self._db_baselines = db_baselines
        self._following = following
        self.unlimited_passed: set[str] | frozenset[str] = frozenset()
        self.staged_rows = pd.DataFrame()

    def fetch_raw_payloads(self, conn: Any, run_id: Any, symbols: Any) -> list[RawPayload]:
        return self._payloads

    def fetch_existing_dates(self, conn: Any, since: Any) -> set[tuple[str, date]]:
        return set()

    def fetch_lookback(self, conn: Any, before: Any, rows: int) -> pd.DataFrame:
        return pd.DataFrame(columns=["symbol", "trade_date", "open", "high", "low", "close", "adjusted_close", "volume", "has_missing_values", "is_preliminary"])

    def fetch_baseline_closes(self, conn: Any, symbols: Any, start_date: date) -> dict[str, tuple[date, float]]:
        return self._db_baselines

    def fetch_following(self, conn: Any, first_dates: Any, last_dates: Any, rows: int, *, unlimited_symbols: set[str] | frozenset[str] = frozenset()) -> pd.DataFrame:
        self.unlimited_passed = unlimited_symbols
        return self._following

    def replace_staging_rows(self, conn: Any, run_id: Any, symbols: Any, rows: pd.DataFrame) -> None:
        self.staged_rows = rows

    def set_transform_counters(self, conn: Any, run_id: Any, symbol: str, *, rows_rejected: int, duplicates_removed: int) -> None:
        pass


def test_out_of_order_backfill_updates_cumulative_return_baseline_and_recalculates_following() -> None:
    settings = Settings(_env_file=None)
    now = datetime(2024, 6, 10, tzinfo=UTC)
    payload = RawPayload(
        symbol="AAPL",
        provider="twelvedata",
        fetched_at=now,
        has_preliminary_bar=False,
        payload={"values": [{"datetime": "2024-01-02", "open": "100", "high": "100", "low": "100", "close": "100", "volume": "10"}]},
    )
    following = pd.DataFrame(
        [
            {
                "symbol": "AAPL",
                "trade_date": date(2024, 6, 3),
                "open": 200.0,
                "high": 200.0,
                "low": 200.0,
                "close": 200.0,
                "adjusted_close": None,
                "volume": 10,
                "has_missing_values": False,
                "is_preliminary": False,
            }
        ]
    )
    following["volume"] = following["volume"].astype("Int64")

    # DB previously had 2024-06-03 (close=200) as earliest baseline; now 2024-01-02 (close=100) arrives.
    repo = _FakeTransformRepo([payload], {"AAPL": (date(2024, 6, 3), 200.0)}, following)
    transform_batch(cast(psycopg.Connection[Any], _DummyConn()), settings, uuid4(), 1, ["AAPL"], repository=repo)

    assert "AAPL" in repo.unlimited_passed
    staged = repo.staged_rows.sort_values("trade_date").reset_index(drop=True)
    assert staged.loc[0, "cumulative_return"] == 0.0
    assert staged.loc[1, "cumulative_return"] == 1.0  # 200 / 100 - 1, not 200 / 200 - 1


class _FakeQualityRepo(QualityRepository):
    def __init__(self, symbols: list[LoadedSymbol]) -> None:
        self._symbols = symbols
        self.saved_status: QualityStatus | None = None
        self.saved_results: list[Any] = []

    def fetch_loaded_symbols(self, conn: Any, run_id: Any) -> list[LoadedSymbol]:
        return self._symbols

    def fetch_row_problems(self, conn: Any, run_id: Any, symbol_ids: Any) -> dict[int, tuple[int, int]]:
        assert symbol_ids == []
        return {}

    def fetch_duplicate_counts(self, conn: Any, symbol_ids: Any) -> dict[int, int]:
        assert symbol_ids == []
        return {}

    def fetch_dates_in_run_range(self, conn: Any, run_id: Any, symbol_ids: Any) -> dict[int, list[date]]:
        assert symbol_ids == []
        return {}

    def replace_results(self, conn: Any, run_id: Any, results: Any) -> None:
        self.saved_results = list(results)

    def set_quality_status(self, conn: Any, run_id: Any, status: QualityStatus) -> None:
        self.saved_status = status


def test_quality_checks_fail_when_new_symbol_has_all_rows_rejected() -> None:
    settings = Settings(_env_file=None)
    repo = _FakeQualityRepo([LoadedSymbol(None, "AAPL", rows_extracted=5, rows_rejected=5, duplicates_removed=0, rows_accounted=0)])

    status = run_quality_checks(cast(psycopg.Connection[Any], _DummyConn()), settings, uuid4(), repository=repo)

    assert status is QualityStatus.FAIL
    assert repo.saved_status is QualityStatus.FAIL
    invalid_rate = next(r for r in repo.saved_results if r.check_name == "invalid_rate")
    assert invalid_rate.status is QualityStatus.FAIL
    assert invalid_rate.symbol_id is None


def test_finalize_run_records_error_type_and_message_on_failure() -> None:
    conn = _DummyConn()
    run_id = uuid4()

    status = finalize_run(
        cast(psycopg.Connection[Any], conn),
        run_id,
        errored=True,
        error_type="QualityCheckFailed",
        error_message="Data quality checks failed",
    )

    assert status == "failed"
    finalize_call = next((sql, params) for sql, params in conn.executed if "UPDATE ops.pipeline_runs" in sql)
    assert finalize_call[1][:3] == ("failed", "QualityCheckFailed", "Data quality checks failed")
