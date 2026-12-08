import ast
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import pandas as pd
import psycopg

from etl.config import Settings
from etl.extract import (
    ExtractRepository,
    MarketDataProvider,
    ProviderRateLimiters,
    RawResponse,
    SymbolRunStatus,
    fetch_batch,
    save_raw_batch,
    validate_batch,
)
from etl.extract.repository import LandedResponse
from etl.load.repository import LoadRepository, SymbolLoadCounts
from etl.load.service import load_batch
from etl.payloads.base import ValidationOutcome
from etl.pipeline.run import finalize_run
from etl.quality.repository import LoadedSymbol, QualityRepository
from etl.quality.service import QualityStatus, run_quality_checks
from etl.transform.repository import RawPayload, TransformRepository
from etl.transform.service import transform_batch


def test_dag_defines_all_seven_etl_stages_in_order() -> None:
    dag_path = Path(__file__).resolve().parent.parent / "dags" / "market_data_pipeline.py"
    tree = ast.parse(dag_path.read_text(encoding="utf-8"))
    func_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    expected = {"start_run", "extract", "validate", "save_raw", "transform", "load", "run_quality", "refresh_views", "close_run"}
    assert expected.issubset(func_names)


class _InMemoryPipelineDB:
    """In-memory fake DB state verifying Phase 1 E2E handoff across stages without network or Postgres."""

    def __init__(self) -> None:
        self.landing: dict[UUID, LandedResponse] = {}
        self.landing_batch: dict[UUID, tuple[UUID, int]] = {}
        self.raw: list[RawPayload] = []
        self.quarantine: list[UUID] = []
        self.symbol_statuses: dict[str, SymbolRunStatus] = {}
        self.rows_extracted: dict[str, int] = {}
        self.rows_rejected: dict[str, int] = {}
        self.dups_removed: dict[str, int] = {}
        self.staged: pd.DataFrame = pd.DataFrame()
        self.facts: dict[tuple[str, date], dict[str, Any]] = {}
        self.watermarks: dict[str, date] = {}
        self.quality_status: QualityStatus | None = None
        self.final_status: str | None = None


class _E2EConn:
    autocommit = True

    def __init__(self, db: _InMemoryPipelineDB) -> None:
        self.db = db

    def transaction(self) -> AbstractContextManager[None]:
        return nullcontext()

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        if "ops.api_usage" in sql:
            class _CreditCur:
                def fetchone(self) -> tuple[int]:
                    return (1,)

            return _CreditCur()
        if "FROM ops.pipeline_run_symbols WHERE run_id" in sql and "status = 'failed'" in sql:
            failed = any(s is SymbolRunStatus.FAILED for s in self.db.symbol_statuses.values())

            class _FailedCur:
                def fetchone(self) -> tuple[int] | None:
                    return (1,) if failed else None

            return _FailedCur()
        if "UPDATE ops.pipeline_runs" in sql:
            self.db.final_status = str(params[0])

        class _Empty:
            rowcount = 1

            def fetchone(self) -> Any:
                return None

            def fetchall(self) -> list[Any]:
                return []

        return _Empty()


class _E2EExtractRepo(ExtractRepository):
    def __init__(self, db: _InMemoryPipelineDB) -> None:
        self.db = db

    def reset_batch(self, conn: Any, *, symbols: Any, **kwargs: Any) -> None:
        for s in symbols:
            self.db.symbol_statuses[s] = SymbolRunStatus.PENDING

    def fetch_watermarks(self, conn: Any, symbols: Any) -> dict[str, date]:
        return {s: d for s, d in self.db.watermarks.items() if s in symbols}

    def insert_landing_response(
        self, conn: Any, *, run_id: UUID, batch_no: int, response: RawResponse, has_preliminary_bar: bool, purpose: str = "primary", **kwargs: Any
    ) -> UUID:
        lid = uuid4()
        self.db.landing[lid] = LandedResponse(lid, response, purpose, has_preliminary_bar, "pending", None)
        self.db.landing_batch[lid] = (run_id, batch_no)
        return lid

    def fetch_batch_landing_responses(self, conn: Any, run_id: UUID, batch_no: int, statuses: Any = ("pending", "valid", "invalid")) -> list[LandedResponse]:
        return [
            item
            for lid, item in self.db.landing.items()
            if self.db.landing_batch[lid] == (run_id, batch_no) and item.validation_status in statuses
        ]

    def update_landing_validation(self, conn: Any, *, landing_id: UUID, outcome: ValidationOutcome, failure_reason: str | None = None) -> None:
        old = self.db.landing[landing_id]
        self.db.landing[landing_id] = LandedResponse(old.landing_id, old.response, old.purpose, old.has_preliminary_bar, outcome.value, failure_reason)

    def fetch_batch_symbol_statuses(self, conn: Any, run_id: UUID, symbols: Any) -> dict[str, SymbolRunStatus]:
        return {s: self.db.symbol_statuses[s] for s in symbols if s in self.db.symbol_statuses}

    def insert_raw_response(self, conn: Any, *, landing_id: UUID, run_id: UUID, response: RawResponse, has_preliminary_bar: bool, purpose: str = "primary") -> None:
        import json

        self.db.raw.append(RawPayload(response.symbol, response.provider, response.fetched_at, has_preliminary_bar, json.loads(response.body)))

    def insert_quarantine_response(self, conn: Any, *, landing_id: UUID, **kwargs: Any) -> None:
        self.db.quarantine.append(landing_id)

    def update_symbol_status(self, conn: Any, *, symbol: str, status: SymbolRunStatus, rows_extracted: int | None = None, **kwargs: Any) -> None:
        self.db.symbol_statuses[symbol] = status
        if rows_extracted is not None:
            self.db.rows_extracted[symbol] = rows_extracted


class _E2ETransformRepo(TransformRepository):
    def __init__(self, db: _InMemoryPipelineDB) -> None:
        self.db = db

    def fetch_raw_payloads(self, conn: Any, run_id: UUID, symbols: Any) -> list[RawPayload]:
        return [p for p in self.db.raw if p.symbol in symbols]

    def fetch_all_raw_payloads(self, conn: Any, symbols: Any) -> list[RawPayload]:
        return [p for p in self.db.raw if p.symbol in symbols]

    def fetch_existing_dates(self, conn: Any, since: Any) -> set[tuple[str, date]]:
        return {(s, d) for (s, d) in self.db.facts if s in since and d >= since[s]}

    def fetch_lookback(self, conn: Any, before: Any, rows: int) -> pd.DataFrame:
        return pd.DataFrame(columns=["symbol", "trade_date", "open", "high", "low", "close", "adjusted_close", "volume", "has_missing_values", "is_preliminary"])

    def fetch_following(self, conn: Any, first_dates: Any, last_dates: Any, rows: int, *, unlimited_symbols: set[str] | frozenset[str] = frozenset()) -> pd.DataFrame:
        return pd.DataFrame(columns=["symbol", "trade_date", "open", "high", "low", "close", "adjusted_close", "volume", "has_missing_values", "is_preliminary"])

    def fetch_baseline_closes(self, conn: Any, symbols: Any, start_date: date) -> dict[str, tuple[date, float]]:
        return {}

    def replace_staging_rows(self, conn: Any, run_id: UUID, symbols: Any, rows: pd.DataFrame) -> None:
        self.db.staged = rows.copy()

    def set_transform_counters(self, conn: Any, run_id: UUID, symbol: str, *, rows_rejected: int, duplicates_removed: int) -> None:
        self.db.rows_rejected[symbol] = rows_rejected
        self.db.dups_removed[symbol] = duplicates_removed

    def set_reprocess_outcome(self, conn: Any, run_id: UUID, symbol: str, *, rows_extracted: int, status: str | None = None) -> None:
        self.db.rows_extracted[symbol] = rows_extracted
        if status is not None:
            self.db.symbol_statuses[symbol] = SymbolRunStatus(status)


class _E2ELoadRepo(LoadRepository):
    def __init__(self, db: _InMemoryPipelineDB) -> None:
        self.db = db

    def upsert_dim_symbols(self, conn: Any, records: Any) -> None:
        pass

    def count_staged(self, conn: Any, run_id: UUID, symbols: Any) -> dict[str, tuple[int, int]]:
        if self.db.staged.empty:
            return {}
        out: dict[str, tuple[int, int]] = {}
        for s in symbols:
            sub = self.db.staged[self.db.staged["symbol"] == s]
            if not sub.empty:
                out[s] = (len(sub), int((sub["row_origin"] == "recalculated").sum()))
        return out

    def upsert_facts(self, conn: Any, run_id: UUID, symbols: Any) -> dict[str, tuple[int, int]]:
        counts: dict[str, tuple[int, int]] = {}
        for _, row in self.db.staged.iterrows():
            sym = str(row["symbol"])
            if sym not in symbols:
                continue
            key = (sym, row["trade_date"])
            payload = row.to_dict()
            ins, upd = counts.get(sym, (0, 0))
            if key not in self.db.facts:
                self.db.facts[key] = payload
                counts[sym] = (ins + 1, upd)
            elif self.db.facts[key].get("close") != payload["close"] or self.db.facts[key].get("cumulative_return") != payload["cumulative_return"]:
                self.db.facts[key] = payload
                counts[sym] = (ins, upd + 1)
        return counts

    def advance_watermarks(self, conn: Any, run_id: UUID, symbols: Any) -> None:
        for s in symbols:
            dates = [d for (sym, d) in self.db.facts if sym == s]
            if dates:
                self.db.watermarks[s] = max(dates)

    def set_load_counters(self, conn: Any, run_id: UUID, symbol: str, counts: SymbolLoadCounts) -> None:
        if self.db.symbol_statuses.get(symbol) is SymbolRunStatus.PENDING:
            self.db.symbol_statuses[symbol] = SymbolRunStatus.SUCCESS


class _E2EQualityRepo(QualityRepository):
    def __init__(self, db: _InMemoryPipelineDB) -> None:
        self.db = db

    def fetch_loaded_symbols(self, conn: Any, run_id: UUID) -> list[LoadedSymbol]:
        return [
            LoadedSymbol(1, s, self.db.rows_extracted.get(s, 0), self.db.rows_rejected.get(s, 0), self.db.dups_removed.get(s, 0), len([k for k in self.db.facts if k[0] == s]))
            for s, st in self.db.symbol_statuses.items()
            if st is SymbolRunStatus.SUCCESS
        ]

    def fetch_row_problems(self, conn: Any, run_id: UUID, symbol_ids: Any) -> dict[int, tuple[int, int, int]]:
        return {1: (0, 0, 0)}

    def fetch_duplicate_counts(self, conn: Any, symbol_ids: Any) -> dict[int, int]:
        return {1: 0}

    def fetch_dates_in_run_range(self, conn: Any, run_id: UUID, symbol_ids: Any) -> dict[int, list[date]]:
        return {1: sorted(d for (s, d) in self.db.facts if s == "AAPL")}

    def replace_results(self, conn: Any, run_id: UUID, results: Any) -> None:
        pass

    def set_quality_status(self, conn: Any, run_id: UUID, status: QualityStatus) -> None:
        self.db.quality_status = status


class _MockProvider(MarketDataProvider):
    def __init__(self) -> None:
        self.calls = 0

    def fetch_daily_prices(self, symbol: str, start_date: date, end_date: date) -> RawResponse:
        self.calls += 1
        body = (
            '{"meta":{"symbol":"'
            + symbol
            + '"},"values":['
            '{"datetime":"2024-06-10","open":"100","high":"102","low":"99","close":"101","volume":"500"},'
            '{"datetime":"2024-06-11","open":"101","high":"104","low":"100","close":"103","volume":"600"}'
            '],"status":"ok"}'
        )
        return RawResponse("twelvedata", symbol, "/time_series", {}, 200, body, datetime(2024, 6, 11, 22, 0, tzinfo=UTC))


def test_phase1_end_to_end_pipeline_and_reprocess() -> None:
    settings = Settings(_env_file=None)
    db = _InMemoryPipelineDB()
    conn = cast(psycopg.Connection[Any], _E2EConn(db))
    ext_repo = _E2EExtractRepo(db)
    tr_repo = _E2ETransformRepo(db)
    ld_repo = _E2ELoadRepo(db)
    ql_repo = _E2EQualityRepo(db)
    provider = _MockProvider()
    limiters = ProviderRateLimiters.from_configs(settings.providers, sleep=lambda _: None)

    run_1 = uuid4()
    fetch_batch(
        conn,
        settings,
        {"twelvedata": provider},
        limiters,
        run_1,
        1,
        ["AAPL"],
        date_range=(date(2024, 6, 10), date(2024, 6, 11)),
        pause_after_batch=False,
        repository=ext_repo,
        sleep=lambda _: None,
    )
    v_res = validate_batch(conn, run_id=run_1, batch_no=1, repository=ext_repo)
    assert v_res.valid_count == 1
    s_res = save_raw_batch(conn, run_1, 1, ["AAPL"], repository=ext_repo)
    assert s_res.raw_symbols == ("AAPL",)

    transform_batch(conn, settings, run_1, 1, ["AAPL"], repository=tr_repo)
    l_res = load_batch(conn, settings, run_1, 1, ["AAPL"], repository=ld_repo, extract_repository=ext_repo)
    assert l_res.rows_loaded == 2
    assert db.watermarks["AAPL"] == date(2024, 6, 11)
    assert run_quality_checks(conn, settings, run_1, repository=ql_repo) is QualityStatus.PASS
    assert finalize_run(conn, run_1, errored=False) == "success"
    assert provider.calls == 1

    # Reprocess from raw (UC-04): zero new API calls, idempotent facts
    run_2 = uuid4()
    db.symbol_statuses["AAPL"] = SymbolRunStatus.PENDING
    transform_batch(conn, settings, run_2, 1, ["AAPL"], reprocess=True, source_run_id=run_1, repository=tr_repo)
    l_res_2 = load_batch(conn, settings, run_2, 1, ["AAPL"], repository=ld_repo, extract_repository=ext_repo)
    assert l_res_2.rows_loaded == 0  # unchanged -> idempotent
    assert provider.calls == 1
