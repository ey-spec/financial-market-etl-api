from datetime import date

import httpx
import pytest

from etl.extract import EodhdClient, TwelveDataClient

START = date(2025, 1, 1)
END = date(2025, 1, 5)


def test_twelvedata_closes_owned_http_client_on_context_exit() -> None:
    with TwelveDataClient("https://example.com", "key", 5.0) as client:
        pass

    with pytest.raises(RuntimeError, match="closed"):
        client.fetch_daily_prices("AAPL", START, END)


def test_twelvedata_does_not_close_injected_http_client() -> None:
    transport = httpx.MockTransport(lambda _req: httpx.Response(200, text="{}"))
    injected = httpx.Client(transport=transport)
    try:
        with TwelveDataClient("https://example.com", "key", 5.0, http_client=injected):
            pass
        assert not injected.is_closed
    finally:
        injected.close()


def test_eodhd_closes_owned_http_client_on_context_exit() -> None:
    with EodhdClient("https://example.com", "token", 5.0) as client:
        pass

    with pytest.raises(RuntimeError, match="closed"):
        client.fetch_daily_prices("AAPL", START, END)


def test_eodhd_does_not_close_injected_http_client() -> None:
    transport = httpx.MockTransport(lambda _req: httpx.Response(200, text="{}"))
    injected = httpx.Client(transport=transport)
    try:
        with EodhdClient("https://example.com", "token", 5.0, http_client=injected):
            pass
        assert not injected.is_closed
    finally:
        injected.close()