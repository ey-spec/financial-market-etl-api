from collections.abc import Callable, Iterable, Mapping
from types import TracebackType
from typing import Self

import httpx

from etl.config import ProviderConfig, Settings
from etl.extract.base import MarketDataProvider
from etl.extract.eodhd import EodhdClient
from etl.extract.twelvedata import TwelveDataClient

ProviderBuilder = Callable[[ProviderConfig, Settings, httpx.Client], MarketDataProvider]


def _build_twelvedata(
    provider_cfg: ProviderConfig,
    settings: Settings,
    http_client: httpx.Client,
) -> MarketDataProvider:
    return TwelveDataClient(
        base_url=provider_cfg.base_url,
        api_key=provider_cfg.api_key.get_secret_value(),
        timeout_seconds=float(settings.request_timeout_seconds),
        http_client=http_client,
    )


def _build_eodhd(
    provider_cfg: ProviderConfig,
    settings: Settings,
    http_client: httpx.Client,
) -> MarketDataProvider:
    return EodhdClient(
        base_url=provider_cfg.base_url,
        api_token=provider_cfg.api_key.get_secret_value(),
        timeout_seconds=float(settings.request_timeout_seconds),
        http_client=http_client,
    )


class ProviderClientBundle:
    """Holds built MarketDataProvider clients sharing one httpx.Client and closes them together."""

    def __init__(
        self,
        clients: Mapping[str, MarketDataProvider],
        http_client: httpx.Client,
        *,
        owns_http_client: bool = True,
    ) -> None:
        self._clients = {name.lower(): client for name, client in clients.items()}
        self._http_client = http_client
        self._owns_http_client = owns_http_client

    @property
    def clients(self) -> Mapping[str, MarketDataProvider]:
        return self._clients

    def for_provider(self, provider: str) -> MarketDataProvider:
        key = provider.lower()
        if key not in self._clients:
            raise KeyError(f"No provider client available for '{provider}'")
        return self._clients[key]

    def close(self) -> None:
        for client in self._clients.values():
            client.close()
        if self._owns_http_client:
            self._http_client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()


class ProviderFactory:
    def __init__(self, builders: Mapping[str, ProviderBuilder] | None = None) -> None:
        self._builders: dict[str, ProviderBuilder] = {
            name.lower(): builder for name, builder in (builders or {}).items()
        }

    @classmethod
    def default(cls) -> "ProviderFactory":
        return cls(
            {
                "twelvedata": _build_twelvedata,
                "eodhd": _build_eodhd,
            }
        )

    def register(self, provider: str, builder: ProviderBuilder) -> None:
        self._builders[provider.lower()] = builder

    def build_clients(
        self,
        settings: Settings,
        *,
        provider_names: Iterable[str] | None = None,
        http_client: httpx.Client | None = None,
    ) -> ProviderClientBundle:
        requested = (
            [name.lower() for name in provider_names]
            if provider_names is not None
            else list(settings.providers.keys())
        )
        known = sorted(self._builders.keys())
        for name in requested:
            if name not in settings.providers:
                raise ValueError(f"Provider '{name}' is not configured in Settings.providers")
            if name not in self._builders:
                raise ValueError(
                    f"Unknown market data provider '{name}'. Registered providers: {', '.join(known)}"
                )

        owns_http = http_client is None
        shared_http = http_client or httpx.Client(timeout=float(settings.request_timeout_seconds))
        built: dict[str, MarketDataProvider] = {}
        try:
            for name in requested:
                built[name] = self._builders[name](settings.providers[name], settings, shared_http)
        except Exception:
            for client in built.values():
                client.close()
            if owns_http:
                shared_http.close()
            raise

        return ProviderClientBundle(built, shared_http, owns_http_client=owns_http)