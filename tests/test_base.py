from dataclasses import FrozenInstanceError
from datetime import UTC, date, datetime

import pytest

from etl.extract.base import MarketDataProvider, RawResponse


def make_response() -> RawResponse:
    return RawResponse("test", "AAPL", "/time_series", {"symbol": "AAPL"}, 200, "{}", datetime.now(UTC))
def test_abstract_provider_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        MarketDataProvider()  # type: ignore[abstract]
def test_provider_missing_the_method_cannot_be_instantiated() -> None:
    class Incomplete(MarketDataProvider):
        pass

    with pytest.raises(TypeError):
        Incomplete()  # type: ignore[abstract]
def test_provider_implementing_the_method_can_be_instantiated() -> None:
    class Complete(MarketDataProvider):
        def fetch_daily_prices(self, symbol: str, start_date: date, end_date: date) -> RawResponse:
            return make_response()

    assert Complete().fetch_daily_prices("AAPL", date(2024, 1, 1), date(2024, 1, 31)).http_status == 200
def test_raw_response_is_immutable() -> None:
    response = make_response()

    with pytest.raises(FrozenInstanceError):
        response.http_status = 500  # type: ignore[misc]
def test_raw_response_keeps_the_body_unchanged() -> None:
    response = RawResponse("test", "AAPL", "/x", {}, 200, "not json {{", datetime.now(UTC))

    assert response.body == "not json {{"