from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, date, datetime, timedelta
from typing import Any, cast
from uuid import uuid4

import pandas as pd
import psycopg
import pytest

from etl.config import Settings
from etl.transform.cleaning import clean_bars
from etl.transform.metrics import compute_metrics
from etl.transform.parsers import EodhdParser, TwelveDataParser
from etl.transform.repository import RawPayload, TransformRepository
from etl.transform.service import transform_batch


def test_parsers_and_clean_bars_dedupe_reject_and_flag() -> None:
    td_payload = {
        "values": [
            {"datetime": "2024-01-02", "open": "10", "high": "12", "low": "9", "close": "11", "volume": "100"},
            {"datetime": "2024-01-03", "open": None, "high": "12", "low": "9", "close": "11.5", "volume": "200"},
            {"datetime": "2024-01-04", "open": "10", "high": "8", "low": "9", "close": "9", "volume": "100"},  # high < low -> reject
            {"datetime": "2024-01-05", "open": "10", "high": "12", "low": "9", "close": "0", "volume": "100"},  # close <= 0 -> reject
            {"datetime": "2024-01-06", "open": "10", "high": "12", "low": "9", "close": "10", "volume": "-1"},  # volume < 0 -> reject
        ]
    }
    older = TwelveDataParser().parse("AAPL", td_payload)
    older["fetched_at"] = datetime(2024, 1, 6, 10, 0, tzinfo=UTC)
    older["is_preliminary"] = False

    newer = TwelveDataParser().parse(
        "AAPL",
        {"values": [{"datetime": "2024-01-02", "open": "10", "high": "12", "low": "9", "close": "11.25", "volume": "150"}]},
    )
    newer["fetched_at"] = datetime(2024, 1, 6, 11, 0, tzinfo=UTC)
    newer["is_preliminary"] = False

    cleaned = clean_bars(pd.concat([older, newer], ignore_index=True))
    assert cleaned.duplicates_removed == 1
    assert cleaned.rows_rejected == 3
    assert len(cleaned.rows) == 2
    assert cleaned.rows.loc[0, "close"] == 11.25  # latest fetch won
    assert bool(cleaned.rows.loc[0, "has_missing_values"]) is False
    assert bool(cleaned.rows.loc[1, "has_missing_values"]) is True

    eod_parsed = EodhdParser().parse("COMI.EGX", [{"date": "2024-01-02", "open": 50, "high": 52, "low": 49, "close": 51, "adjusted_close": 51, "volume": 1000}])
    assert len(eod_parsed) == 1
    assert eod_parsed.loc[0, "adjusted_close"] == 51.0


def test_compute_metrics_calculates_expected_returns_and_windows() -> None:
    start = date(2024, 1, 1)
    rows = []
    for i in range(5):
        rows.append(
            {
                "symbol": "AAPL",
                "trade_date": start + timedelta(days=i),
                "open": 100.0 + i,
                "high": 105.0 + i,
                "low": 95.0 + i,
                "close": 100.0 * (1.1**i),
                "adjusted_close": None,
                "volume": 1000 + i * 100,
                "has_missing_values": False,
                "is_preliminary": False,
            }
        )
    df = pd.DataFrame(rows)
    df["volume"] = df["volume"].astype("Int64")

    res = compute_metrics(df, short=2, long=3, start_date=start)
    assert pd.isna(res.loc[0, "daily_return"])
    assert res.loc[1, "daily_return"] == pytest.approx(0.1)
    assert pd.isna(res.loc[0, "ma_short"])
    assert res.loc[1, "ma_short"] == pytest.approx((100.0 + 110.0) / 2)
    assert pd.isna(res.loc[1, "ma_long"])
    assert res.loc[2, "ma_long"] == pytest.approx((100.0 + 110.0 + 121.0) / 3)
    assert res.loc[2, "rolling_high_long"] == 107.0
    assert res.loc[2, "rolling_low_long"] == 95.0
    assert res.loc[2, "cumulative_return"] == pytest.approx(0.21)


class _ReprocessRepo(TransformRepository):
    def __init__(self, payloads: list[RawPayload]) -> None:
        self._payloads = payloads
        self.staged = pd.DataFrame()
        self.reprocess_outcomes: list[tuple[str, int, str | None]] = []

    def fetch_raw_payloads(self, conn: Any, run_id: Any, symbols: Any) -> list[RawPayload]:
        return [p for p in self._payloads if p.symbol in symbols]

    def fetch_all_raw_payloads(self, conn: Any, symbols: Any) -> list[RawPayload]:
        return [p for p in self._payloads if p.symbol in symbols]

    def fetch_existing_dates(self, conn: Any, since: Any) -> set[tuple[str, date]]:
        return set()

    def fetch_lookback(self, conn: Any, before: Any, rows: int) -> pd.DataFrame:
        return pd.DataFrame(columns=["symbol", "trade_date", "open", "high", "low", "close", "adjusted_close", "volume", "has_missing_values", "is_preliminary"])

    def fetch_following(self, conn: Any, first_dates: Any, last_dates: Any, rows: int, *, unlimited_symbols: set[str] | frozenset[str] = frozenset()) -> pd.DataFrame:
        return pd.DataFrame(columns=["symbol", "trade_date", "open", "high", "low", "close", "adjusted_close", "volume", "has_missing_values", "is_preliminary"])

    def fetch_baseline_closes(self, conn: Any, symbols: Any, start_date: date) -> dict[str, tuple[date, float]]:
        return {}

    def replace_staging_rows(self, conn: Any, run_id: Any, symbols: Any, rows: pd.DataFrame) -> None:
        self.staged = rows

    def set_transform_counters(self, conn: Any, run_id: Any, symbol: str, *, rows_rejected: int, duplicates_removed: int) -> None:
        pass

    def set_reprocess_outcome(self, conn: Any, run_id: Any, symbol: str, *, rows_extracted: int, status: str | None = None) -> None:
        self.reprocess_outcomes.append((symbol, rows_extracted, status))


class _NoopConn:
    autocommit = True

    def transaction(self) -> AbstractContextManager[None]:
        return nullcontext()


def test_transform_batch_reprocess_filters_date_range_and_handles_empty() -> None:
    settings = Settings(_env_file=None)
    payload = RawPayload(
        symbol="AAPL",
        provider="twelvedata",
        fetched_at=datetime(2024, 6, 1, tzinfo=UTC),
        has_preliminary_bar=False,
        payload={
            "values": [
                {"datetime": "2024-01-02", "open": "10", "high": "11", "low": "9", "close": "10", "volume": "100"},
                {"datetime": "2024-01-03", "open": "11", "high": "12", "low": "10", "close": "11", "volume": "100"},
                {"datetime": "2024-01-04", "open": "12", "high": "13", "low": "11", "close": "12", "volume": "100"},
            ]
        },
    )
    repo = _ReprocessRepo([payload])
    res = transform_batch(
        cast(psycopg.Connection[Any], _NoopConn()),
        settings,
        uuid4(),
        1,
        ["AAPL", "MSFT"],
        reprocess=True,
        date_range=(date(2024, 1, 3), date(2024, 1, 3)),
        repository=repo,
    )
    assert res.rows_staged == 1
    assert list(repo.staged["trade_date"]) == [date(2024, 1, 3)]
    # MSFT had zero raw rows in range -> marked no_new_data without error (UC-04 A1)
    assert ("MSFT", 0, "no_new_data") in repo.reprocess_outcomes
    assert ("AAPL", 1, None) in repo.reprocess_outcomes
