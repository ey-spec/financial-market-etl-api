import logging
import random
import time
from collections.abc import Callable

from etl.extract.base import RawResponse

_LOGGER = logging.getLogger(__name__)
LoggerLike = logging.Logger | logging.LoggerAdapter[logging.Logger]


def compute_backoff_seconds(attempt: int, base: float, maximum: float) -> float:
    delay: float = min(base * 2 ** (attempt - 1), maximum)
    jitter: float = random.uniform(0, delay * 0.1)
    return min(delay + jitter, maximum)


def is_retryable_status(http_status: int) -> bool:
    return http_status == 429 or 500 <= http_status <= 599


def call_with_retry(
    call: Callable[[], RawResponse],
    max_retries: int,
    base: float,
    maximum: float,
    retryable_exceptions: tuple[type[Exception], ...] = (),
    sleep: Callable[[float], None] = time.sleep,
    rate_limit_wait: Callable[[], float] | None = None,
    logger: LoggerLike | None = None,
) -> RawResponse:
    log = logger or _LOGGER
    attempt = 0
    while True:
        try:
            response = call()
        except retryable_exceptions as exc:
            if attempt >= max_retries:
                raise
            attempt += 1
            wait = compute_backoff_seconds(attempt, base, maximum)
            log.warning(
                "Retrying call after exception (attempt=%d/%d, wait=%.2fs, error=%s)",
                attempt,
                max_retries,
                wait,
                type(exc).__name__,
            )
            sleep(wait)
        else:
            if not is_retryable_status(response.http_status) or attempt >= max_retries:
                return response
            attempt += 1
            wait = compute_backoff_seconds(attempt, base, maximum)
            if response.http_status == 429 and rate_limit_wait is not None:
                wait = max(wait, rate_limit_wait())
            log.warning(
                "Retrying call after HTTP status (attempt=%d/%d, wait=%.2fs, status=%d)",
                attempt,
                max_retries,
                wait,
                response.http_status,
            )
            sleep(wait)