from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from etl.config import ProviderConfig


@dataclass(frozen=True)
class PlannedBatch:
    batch_no: int
    provider: str
    symbols: tuple[str, ...]


def order_symbols(
    symbols: Sequence[str],
    watermarks: Mapping[str, date],
    previous_statuses: Mapping[str, str],
) -> list[str]:
    """Order symbols: deferred first, then no watermark, then oldest watermark, tie-broken by symbol."""
    unique_symbols = list(dict.fromkeys(symbols))

    def sort_key(symbol: str) -> tuple[int, date, str]:
        if previous_statuses.get(symbol) == "deferred":
            return (0, date.min, symbol)
        if symbol not in watermarks:
            return (1, date.min, symbol)
        return (2, watermarks[symbol], symbol)

    return sorted(unique_symbols, key=sort_key)


def plan_batches(
    symbols: Sequence[str],
    provider_map: Mapping[str, str],
    providers: Mapping[str, ProviderConfig],
    watermarks: Mapping[str, date],
    previous_statuses: Mapping[str, str],
) -> list[PlannedBatch]:
    """Order symbols by priority and partition into provider-pure batches up to batch_size."""
    ordered = order_symbols(symbols, watermarks, previous_statuses)
    if not ordered:
        return []

    by_provider: dict[str, list[str]] = defaultdict(list)
    provider_order: list[str] = []

    for symbol in ordered:
        if symbol not in provider_map:
            raise ValueError(f"No provider mapped for symbol '{symbol}'")
        provider = provider_map[symbol].lower()
        if provider not in providers:
            raise ValueError(f"Provider '{provider}' for symbol '{symbol}' is not configured")
        if provider not in by_provider:
            provider_order.append(provider)
        by_provider[provider].append(symbol)

    batches: list[PlannedBatch] = []
    batch_no = 1
    for provider in provider_order:
        batch_size = providers[provider].batch_size
        provider_symbols = by_provider[provider]
        for idx in range(0, len(provider_symbols), batch_size):
            chunk = tuple(provider_symbols[idx : idx + batch_size])
            batches.append(PlannedBatch(batch_no=batch_no, provider=provider, symbols=chunk))
            batch_no += 1

    return batches