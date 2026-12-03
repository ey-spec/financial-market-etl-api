from datetime import date

import httpx
import pytest

from etl.extract.base import MarketDataProvider
from etl.extract.twelvedata import TwelveDataClient

OK_BODY = '{"meta":{"symbol":"AAPL"},"values":[],"status":"ok"}'


def make_client(handler: httpx.MockTransport | None = None, status: int = 200, body: str = OK_BODY) -> tuple[TwelveDataClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, text=body)

    http = httpx.Client(transport=handler or httpx.MockTransport(respond))
    return TwelveDataClient("https://api.test/", "secret-key", 5, http_client=http), seen
def fetch(client: TwelveDataClient):
    return client.fetch_daily_prices("AAPL", date(2026, 1, 1), date(2026, 1, 31))
def test_client_is_a_market_data_provider() -> None:
    client, _ = make_client()

    assert isinstance(client, MarketDataProvider)
def test_sends_one_request_to_time_series_with_expected_params() -> None:
    client, seen = make_client()

    fetch(client)

    assert len(seen) == 1
    assert seen[0].url.path == "/time_series"
    params = dict(seen[0].url.params)
    assert params == {
        "symbol": "AAPL",
        "interval": "1day",
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "outputsize": "5000",
        "order": "ASC",
    }
def test_api_key_goes_in_header_not_in_url() -> None:
    client, seen = make_client()

    response = fetch(client)

    assert seen[0].headers["Authorization"] == "apikey secret-key"
    assert "secret-key" not in str(seen[0].url)
    assert "secret-key" not in response.source_endpoint
    assert "secret-key" not in str(response.request_params)
def test_response_carries_status_body_and_metadata_unchanged() -> None:
    client, _ = make_client(body=OK_BODY)

    response = fetch(client)

    assert response.provider == "twelvedata"
    assert response.symbol == "AAPL"
    assert response.source_endpoint == "/time_series"
    assert response.http_status == 200
    assert response.body == OK_BODY
    assert response.fetched_at.tzinfo is not None
@pytest.mark.parametrize("status", [400, 401, 404, 429, 500, 503])
def test_error_statuses_are_reported_not_raised(status: int) -> None:
    client, _ = make_client(status=status, body=f'{{"code":{status},"status":"error"}}')
    response = fetch(client)

    assert response.http_status == status
def test_non_json_body_is_kept_as_is() -> None:
    client, _ = make_client(body="<html>oops</html>")

    assert fetch(client).body == "<html>oops</html>"
def test_transport_errors_propagate_to_the_retry_layer() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out")

    client, _ = make_client(handler=httpx.MockTransport(boom))

    with pytest.raises(httpx.TransportError):
        fetch(client)
def test_trailing_slash_in_base_url_is_handled() -> None:
    client, seen = make_client()

    fetch(client)

    assert str(seen[0].url).startswith("https://api.test/time_series")