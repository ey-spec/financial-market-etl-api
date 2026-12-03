# orchastration layer
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import partial
from typing import Any

import httpx
import psycopg

from etl.extract.base import MarketDataProvider, RawResponse
from etl.extract.credits import reserve_credit
from etl.extract.retry import call_with_retry

RETRYABLE_EXCEPTIONS: tuple[type[Exception], ...] = (
    httpx.TimeoutException,
    httpx.TransportError,
)


class FetchStatus(StrEnum):
    FETCHED = "fetched"
    DEFERRED = "deferred"
    FAILED = "failed"


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    client: MarketDataProvider
    daily_limit: int


@dataclass(frozen=True)
class RetryConfig:
    max_retries: int = 3
    base_seconds: float = 1.0
    max_seconds: float = 30.0


@dataclass(frozen=True)
class FetchResult:
    symbol: str
    status: FetchStatus
    provider: str | None = None
    response: RawResponse | None = None
    error: str | None = None


def fetch_symbol(
    conn: psycopg.Connection[Any],
    providers: Sequence[ProviderSpec],
    symbol: str,
    start_date: date,
    end_date: date,
    retry_config: RetryConfig | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> FetchResult:
    if not providers:
        return FetchResult(
            symbol=symbol,
            status=FetchStatus.FAILED,
            error="No providers configured",
        )

    cfg = retry_config or RetryConfig()
    last_provider: str | None = None
    last_response: RawResponse | None = None
    last_error: str | None = None
    attempted_call = False

    for spec in providers:
        if not reserve_credit(conn, spec.name, spec.daily_limit):
            continue

        attempted_call = True
        last_provider = spec.name
        try:
            response = call_with_retry(
                call=partial(spec.client.fetch_daily_prices, symbol, start_date, end_date),
                max_retries=cfg.max_retries,
                base=cfg.base_seconds,
                maximum=cfg.max_seconds,
                retryable_exceptions=RETRYABLE_EXCEPTIONS,
                sleep=sleep,
            )
        except httpx.HTTPError as exc:
            last_response = None
            last_error = f"{type(exc).__name__}: {exc}"
            continue

        if 200 <= response.http_status < 300:
            return FetchResult(
                symbol=symbol,
                status=FetchStatus.FETCHED,
                provider=spec.name,
                response=response,
            )

        last_response = response
        last_error = f"HTTP {response.http_status}"

    if not attempted_call:
        return FetchResult(symbol=symbol, status=FetchStatus.DEFERRED)

    return FetchResult(
        symbol=symbol,
        status=FetchStatus.FAILED,
        provider=last_provider,
        response=last_response,
        error=last_error,
    )