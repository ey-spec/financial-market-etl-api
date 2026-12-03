from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from types import TracebackType
from typing import Self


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

    def close(self) -> None: # noqa: B027
        """Release any underlying resources."""

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()