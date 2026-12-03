from datetime import UTC, date, datetime

import httpx

from etl.extract.base import MarketDataProvider, RawResponse

ENDPOINT = "/time_series"


class TwelveDataClient(MarketDataProvider):
    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout_seconds: float,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._owns_http = http_client is None
        self._http = http_client or httpx.Client()

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def fetch_daily_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> RawResponse:
        params = {
            "symbol": symbol,
            "interval": "1day",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "outputsize": "5000",
            "order": "ASC",
        }

        response = self._http.get(
            f"{self._base_url}{ENDPOINT}",
            params=params,
            headers={
                "Authorization": f"apikey {self._api_key}",
            },
            timeout=self._timeout,
        )

        return RawResponse(
            provider="twelvedata",
            symbol=symbol,
            source_endpoint=ENDPOINT,
            request_params=params,
            http_status=response.status_code,
            body=response.text,
            fetched_at=datetime.now(UTC),
        )