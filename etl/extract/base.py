from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class RawResponse:
    provider: str
    symbol: str
    source_endpoint: str
    request_params: dict[str, str]   # never contains the API key
    http_status: int
    body: str                        # unchanged text, even if it's not valid JSON
    fetched_at: datetime             # UTC


class MarketDataProvider(ABC):
    @abstractmethod
    def fetch_daily_prices(self, symbol: str, start_date: date, end_date: date) -> RawResponse:
        """Fetch daily OHLCV bars for one symbol and return the response untouched."""