from datetime import UTC, date, datetime

import httpx

from etl.extract.base import MarketDataProvider, RawResponse


class EodhdClient(MarketDataProvider):
    def __init__(
        self,
        base_url: str,
        api_token: str,
        timeout_seconds: float,
        default_exchange: str = "US",
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_token = api_token
        self._timeout = timeout_seconds
        self._default_exchange = default_exchange
        self._owns_http = http_client is None
        self._http = http_client or httpx.Client()

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def _to_eodhd_symbol(self, symbol: str) -> str:
        return (
            symbol
            if "." in symbol
            else f"{symbol}.{self._default_exchange}"
        )

    def fetch_daily_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> RawResponse:
        eodhd_symbol = self._to_eodhd_symbol(symbol)
        endpoint = f"/eod/{eodhd_symbol}"

        params = {
            "from": start_date.isoformat(),
            "to": end_date.isoformat(),
            "period": "d",
            "fmt": "json",
        }

        response = self._http.get(
            f"{self._base_url}{endpoint}",
            params={
                **params,
                "api_token": self._api_token,
            },
            timeout=self._timeout,
        )

        return RawResponse(
            provider="eodhd",
            symbol=symbol,
            source_endpoint=endpoint,
            request_params=params,
            http_status=response.status_code,
            body=response.text,
            fetched_at=datetime.now(UTC),
        )