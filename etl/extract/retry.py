import random
import time
from collections.abc import Callable

from etl.extract.base import RawResponse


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
) -> RawResponse:
    attempt = 0
    while True:
        try:
            response = call()
        except retryable_exceptions:
            if attempt >= max_retries:
                raise
        else:
            if not is_retryable_status(response.http_status) or attempt >= max_retries:
                return response
        attempt += 1
        sleep(compute_backoff_seconds(attempt, base, maximum))