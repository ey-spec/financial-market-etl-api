import threading
import time
from collections import deque
from collections.abc import Callable, Mapping

from etl.config import ProviderConfig


class RollingRateLimiter:
    """Thread-safe rolling window rate limiter for a single provider."""

    def __init__(
        self,
        max_calls: int,
        window_seconds: float = 60.0,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if max_calls <= 0:
            raise ValueError("max_calls must be positive")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self._max_calls = max_calls
        self._window_seconds = window_seconds
        self._monotonic = monotonic
        self._sleep = sleep
        self._timestamps: deque[float] = deque()
        self._lock = threading.Lock()

    def _evict_expired(self, now: float) -> None:
        while self._timestamps and (self._timestamps[0] + self._window_seconds) <= now:
            self._timestamps.popleft()

    def seconds_until_next_window(self) -> float:
        """Return seconds until the oldest recorded call expires (or a full window if empty)."""
        with self._lock:
            now = self._monotonic()
            self._evict_expired(now)
            if not self._timestamps:
                return self._window_seconds
            return max(0.0, (self._timestamps[0] + self._window_seconds) - now)

    def acquire(self) -> float:
        """Wait if needed until a request slot is available, record the call, and return seconds waited."""
        total_waited = 0.0
        with self._lock:
            while True:
                now = self._monotonic()
                self._evict_expired(now)
                if len(self._timestamps) < self._max_calls:
                    self._timestamps.append(now)
                    return total_waited
                wait = (self._timestamps[0] + self._window_seconds) - now
                if wait > 0:
                    self._sleep(wait)
                    total_waited += wait
                else:
                    self._timestamps.popleft()


class ProviderRateLimiters:
    """Holds one independent RollingRateLimiter per configured provider."""

    def __init__(
        self,
        limiters: Mapping[str, RollingRateLimiter],
    ) -> None:
        self._limiters = {name.lower(): limiter for name, limiter in limiters.items()}

    @classmethod
    def from_configs(
        cls,
        providers: Mapping[str, ProviderConfig],
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> "ProviderRateLimiters":
        return cls(
            {
                name: RollingRateLimiter(
                    max_calls=cfg.per_minute_limit,
                    window_seconds=60.0,
                    monotonic=monotonic,
                    sleep=sleep,
                )
                for name, cfg in providers.items()
            }
        )

    def for_provider(self, provider: str) -> RollingRateLimiter:
        key = provider.lower()
        if key not in self._limiters:
            raise KeyError(f"No rate limiter configured for provider '{provider}'")
        return self._limiters[key]