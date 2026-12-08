from abc import ABC, abstractmethod
from typing import Any

import pandas as pd

from etl.payloads.base import parse_finite_number, parse_iso_bar_date

PARSED_COLUMNS = ("symbol", "trade_date", "open", "high", "low", "close", "adjusted_close", "volume")
PRICE_COLUMNS = ("open", "high", "low", "close", "adjusted_close")


class PayloadParser(ABC):
    # Template Method: parse() is the fixed algorithm, subclasses only say where the bars are and what the date key is called
    date_key: str

    @abstractmethod
    def extract_bars(self, payload: Any) -> list[dict[str, Any]]:
        """Return the list of daily bars inside one provider payload (empty for a no-data response)."""

    def parse(self, symbol: str, payload: Any) -> pd.DataFrame:
        records = [self._to_record(symbol, bar) for bar in self.extract_bars(payload)]
        frame = pd.DataFrame(records, columns=list(PARSED_COLUMNS))
        return frame.astype({**{col: "float64" for col in PRICE_COLUMNS}, "volume": "float64"})

    def _to_record(self, symbol: str, bar: dict[str, Any]) -> dict[str, Any]:
        record: dict[str, Any] = {
            "symbol": symbol,
            "trade_date": parse_iso_bar_date(bar[self.date_key]),
            "volume": parse_finite_number(bar.get("volume"), allow_null=True),
        }
        for col in PRICE_COLUMNS:
            record[col] = parse_finite_number(bar.get(col), allow_null=True)
        return record


class TwelveDataParser(PayloadParser):
    date_key = "datetime"

    def extract_bars(self, payload: Any) -> list[dict[str, Any]]:
        values = payload.get("values") if isinstance(payload, dict) else None
        return values if isinstance(values, list) else []


class EodhdParser(PayloadParser):
    date_key = "date"

    def extract_bars(self, payload: Any) -> list[dict[str, Any]]:
        return payload if isinstance(payload, list) else []


class ParserRegistry:
    def __init__(self, parsers: dict[str, PayloadParser]) -> None:
        self._parsers = {name.lower(): parser for name, parser in parsers.items()}

    @classmethod
    def default(cls) -> "ParserRegistry":
        return cls({"twelvedata": TwelveDataParser(), "eodhd": EodhdParser()})

    def for_provider(self, provider: str) -> PayloadParser:
        key = provider.lower()
        if key not in self._parsers:
            raise KeyError(f"No parser registered for provider '{provider}'")
        return self._parsers[key]