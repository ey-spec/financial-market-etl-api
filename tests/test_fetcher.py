from datetime import UTC, date, datetime
from typing import Any, cast

import httpx
import psycopg
import pytest

from etl.extract import (
    FetchStatus,
    MarketDataProvider,
    ProviderSpec,
    RawResponse,
    RetryConfig,
    fetch_symbol,
)

START = date(2025, 1, 1)
END = date(2025, 1, 31)
DUMMY_CONN = cast(psycopg.Connection[Any], object())


def make_response(provider: str, symbol: str = "AAPL", status: int = 200, body: str = "{}") -> RawResponse:
    return RawResponse(
        provider=provider,
        symbol=symbol,
        source_endpoint="/prices",
        request_params={"symbol": symbol},
        http_status=status,
        body=body,
        fetched_at=datetime.now(UTC),
    )


class StubProvider(MarketDataProvider):
    def __init__(self, outcomes: list[RawResponse | Exception]) -> None:
        self._outcomes = list(outcomes)
        self.calls = 0

    def fetch_daily_prices(self, symbol: str, start_date: date, end_date: date) -> RawResponse:
        self.calls += 1
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_fetch_symbol_fails_when_no_providers_configured() -> None:
    result = fetch_symbol(DUMMY_CONN, [], "AAPL", START, END, sleep=lambda _: None)

    assert result.status is FetchStatus.FAILED
    assert result.provider is None
    assert result.response is None
    assert result.error == "No providers configured"


def test_fetch_symbol_returns_primary_response_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, _p, _l: True)
    primary = StubProvider([make_response("twelvedata", status=200)])
    secondary = StubProvider([make_response("eodhd", status=200)])

    result = fetch_symbol(
        DUMMY_CONN,
        [
            ProviderSpec("twelvedata", primary, 800),
            ProviderSpec("eodhd", secondary, 20),
        ],
        "AAPL",
        START,
        END,
        sleep=lambda _: None,
    )

    assert result.status is FetchStatus.FETCHED
    assert result.provider == "twelvedata"
    assert result.response is not None
    assert result.response.http_status == 200
    assert result.error is None
    assert primary.calls == 1
    assert secondary.calls == 0


def test_fetch_symbol_falls_back_when_primary_out_of_credits(monkeypatch: pytest.MonkeyPatch) -> None:
    budgets = {"twelvedata": False, "eodhd": True}
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, p, _l: budgets[p])
    primary = StubProvider([make_response("twelvedata")])
    secondary = StubProvider([make_response("eodhd")])

    result = fetch_symbol(
        DUMMY_CONN,
        [
            ProviderSpec("twelvedata", primary, 800),
            ProviderSpec("eodhd", secondary, 20),
        ],
        "AAPL",
        START,
        END,
        sleep=lambda _: None,
    )

    assert result.status is FetchStatus.FETCHED
    assert result.provider == "eodhd"
    assert primary.calls == 0
    assert secondary.calls == 1


def test_fetch_symbol_defers_when_all_providers_out_of_credits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, _p, _l: False)
    primary = StubProvider([make_response("twelvedata")])
    secondary = StubProvider([make_response("eodhd")])

    result = fetch_symbol(
        DUMMY_CONN,
        [
            ProviderSpec("twelvedata", primary, 800),
            ProviderSpec("eodhd", secondary, 20),
        ],
        "AAPL",
        START,
        END,
        sleep=lambda _: None,
    )

    assert result.status is FetchStatus.DEFERRED
    assert result.provider is None
    assert result.response is None
    assert result.error is None
    assert primary.calls == 0
    assert secondary.calls == 0


def test_fetch_symbol_retries_retryable_status_before_succeeding(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, _p, _l: True)
    sleeps: list[float] = []
    primary = StubProvider([
        make_response("twelvedata", status=503),
        make_response("twelvedata", status=200),
    ])

    result = fetch_symbol(
        DUMMY_CONN,
        [ProviderSpec("twelvedata", primary, 800)],
        "AAPL",
        START,
        END,
        retry_config=RetryConfig(max_retries=2, base_seconds=0.5, max_seconds=5.0),
        sleep=sleeps.append,
    )

    assert result.status is FetchStatus.FETCHED
    assert result.provider == "twelvedata"
    assert primary.calls == 2
    assert len(sleeps) == 1


def test_fetch_symbol_falls_back_after_primary_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, _p, _l: True)
    sleeps: list[float] = []
    primary = StubProvider([
        httpx.ReadTimeout("timed out"),
        httpx.ReadTimeout("timed out"),
    ])
    secondary = StubProvider([make_response("eodhd", status=200)])

    result = fetch_symbol(
        DUMMY_CONN,
        [
            ProviderSpec("twelvedata", primary, 800),
            ProviderSpec("eodhd", secondary, 20),
        ],
        "AAPL",
        START,
        END,
        retry_config=RetryConfig(max_retries=1, base_seconds=0.1, max_seconds=1.0),
        sleep=sleeps.append,
    )

    assert result.status is FetchStatus.FETCHED
    assert result.provider == "eodhd"
    assert primary.calls == 2
    assert secondary.calls == 1
    assert len(sleeps) == 1


def test_fetch_symbol_falls_back_after_non_2xx_status(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, _p, _l: True)
    primary = StubProvider([make_response("twelvedata", status=404)])
    secondary = StubProvider([make_response("eodhd", status=200)])

    result = fetch_symbol(
        DUMMY_CONN,
        [
            ProviderSpec("twelvedata", primary, 800),
            ProviderSpec("eodhd", secondary, 20),
        ],
        "AAPL",
        START,
        END,
        retry_config=RetryConfig(max_retries=1),
        sleep=lambda _: None,
    )

    assert result.status is FetchStatus.FETCHED
    assert result.provider == "eodhd"
    assert primary.calls == 1
    assert secondary.calls == 1


def test_fetch_symbol_returns_failed_when_all_providers_return_non_2xx(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, _p, _l: True)
    primary = StubProvider([make_response("twelvedata", status=400)])
    secondary = StubProvider([make_response("eodhd", status=502)])

    result = fetch_symbol(
        DUMMY_CONN,
        [
            ProviderSpec("twelvedata", primary, 800),
            ProviderSpec("eodhd", secondary, 20),
        ],
        "AAPL",
        START,
        END,
        retry_config=RetryConfig(max_retries=0),
        sleep=lambda _: None,
    )

    assert result.status is FetchStatus.FAILED
    assert result.provider == "eodhd"
    assert result.response is not None
    assert result.response.http_status == 502
    assert result.error == "HTTP 502"


def test_fetch_symbol_returns_failed_when_all_providers_raise_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, _p, _l: True)
    primary = StubProvider([httpx.ConnectError("connection refused")])

    result = fetch_symbol(
        DUMMY_CONN,
        [ProviderSpec("twelvedata", primary, 800)],
        "AAPL",
        START,
        END,
        retry_config=RetryConfig(max_retries=0),
        sleep=lambda _: None,
    )

    assert result.status is FetchStatus.FAILED
    assert result.provider == "twelvedata"
    assert result.response is None
    assert result.error is not None
    assert "ConnectError" in result.error


def test_fetch_symbol_returns_failed_not_deferred_if_primary_failed_and_secondary_out_of_credits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    budgets = {"twelvedata": True, "eodhd": False}
    monkeypatch.setattr("etl.extract.fetcher.reserve_credit", lambda _c, p, _l: budgets[p])
    primary = StubProvider([make_response("twelvedata", status=500)])
    secondary = StubProvider([make_response("eodhd", status=200)])

    result = fetch_symbol(
        DUMMY_CONN,
        [
            ProviderSpec("twelvedata", primary, 800),
            ProviderSpec("eodhd", secondary, 20),
        ],
        "AAPL",
        START,
        END,
        retry_config=RetryConfig(max_retries=0),
        sleep=lambda _: None,
    )

    assert result.status is FetchStatus.FAILED
    assert result.provider == "twelvedata"
    assert result.error == "HTTP 500"
    assert secondary.calls == 0