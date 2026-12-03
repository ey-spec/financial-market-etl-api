from datetime import date

import httpx
import pytest

from etl.extract.base import MarketDataProvider, RawResponse
from etl.extract.eodhd import EodhdClient

OK_BODY = '[{"date":"2026-01-02","open":1,"high":2,"low":1,"close":2,"adjusted_close":2,"volume":10}]'


def make_client(
    handler: httpx.MockTransport | None = None,
    status: int = 200,
    body: str = OK_BODY,
    default_exchange: str = "US",
) -> tuple[EodhdClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, text=body)

    http = httpx.Client(transport=handler or httpx.MockTransport(respond))
    return EodhdClient("https://eodhd.test/api/", "secret-token", 5, default_exchange, http_client=http), seen

def fetch(client: EodhdClient, symbol: str = "AAPL") -> RawResponse:
    return client.fetch_daily_prices(symbol, date(2026, 1, 1), date(2026, 1, 31))
def test_client_is_a_market_data_provider() -> None:
    client, _ = make_client()

    assert isinstance(client, MarketDataProvider)
def test_symbol_without_suffix_gets_the_default_exchange() -> None:
    client, seen = make_client()

    response = fetch(client, "AAPL")

    assert seen[0].url.path == "/api/eod/AAPL.US"
    assert response.source_endpoint == "/eod/AAPL.US"
def test_symbol_with_suffix_is_used_as_is() -> None:
    client, seen = make_client()

    fetch(client, "COMI.EGX")

    assert seen[0].url.path == "/api/eod/COMI.EGX"
def test_default_exchange_is_configurable() -> None:
    client, seen = make_client(default_exchange="LSE")

    fetch(client, "VOD")

    assert seen[0].url.path == "/api/eod/VOD.LSE"
def test_returned_symbol_is_the_original_one() -> None:
    client, _ = make_client()

    assert fetch(client, "AAPL").symbol == "AAPL"
def test_sends_expected_query_params_including_token() -> None:
    client, seen = make_client()

    fetch(client)

    assert dict(seen[0].url.params) == {
        "from": "2026-01-01",
        "to": "2026-01-31",
        "period": "d",
        "fmt": "json",
        "api_token": "secret-token",
    }
def test_token_is_sent_but_never_stored_in_the_response() -> None:
    client, _ = make_client()

    response = fetch(client)

    assert "api_token" not in response.request_params
    assert "secret-token" not in str(response.request_params)
    assert "secret-token" not in response.source_endpoint
def test_response_carries_status_body_and_metadata_unchanged() -> None:
    client, _ = make_client(body=OK_BODY)

    response = fetch(client)

    assert response.provider == "eodhd"
    assert response.http_status == 200
    assert response.body == OK_BODY
    assert response.fetched_at.tzinfo is not None
@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500, 503])
def test_error_statuses_are_reported_not_raised(status: int) -> None:
    client, _ = make_client(status=status, body="error")

    assert fetch(client).http_status == status
def test_empty_array_is_reported_as_is() -> None:
    client, _ = make_client(body="[]")

    assert fetch(client).body == "[]"
def test_transport_errors_propagate_to_the_retry_layer() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out")

    client, _ = make_client(handler=httpx.MockTransport(boom))

    with pytest.raises(httpx.TransportError):
        fetch(client)