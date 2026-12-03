from datetime import UTC, datetime

import pytest

from etl.extract.base import RawResponse
from etl.extract.retry import call_with_retry, compute_backoff_seconds, is_retryable_status


def make_response(status: int) -> RawResponse:
    return RawResponse("test", "AAPL", "/time_series", {}, status, "{}", datetime.now(UTC))
def make_call(script: list[int | Exception]):
    # A fake provider: each call takes the next item. An Exception is raised, a number becomes a response with that status.
    items = list(script)

    def call() -> RawResponse:
        item = items.pop(0)
        if isinstance(item, Exception):
            raise item
        return make_response(item)

    return call

# BACKOFF
@pytest.mark.parametrize(("attempt", "raw_delay"), [(1, 2.0), (2, 4.0), (3, 8.0), (4, 16.0), (5, 32.0)])
def test_backoff_doubles_each_attempt_with_up_to_ten_percent_jitter(attempt: int, raw_delay: float) -> None:
    result = compute_backoff_seconds(attempt, 2.0, 60.0)

    assert raw_delay <= result <= raw_delay * 1.1
@pytest.mark.parametrize("attempt", [6, 7, 10, 50])
def test_backoff_is_capped_at_the_maximum(attempt: int) -> None:
    assert compute_backoff_seconds(attempt, 2.0, 60.0) == 60.0
def test_backoff_jitter_never_pushes_past_the_maximum() -> None:
    for _ in range(200):
        assert compute_backoff_seconds(5, 2.0, 33.0) <= 33.0

# RETRYABLE STATUS TABLE
@pytest.mark.parametrize("status", [429, 500, 502, 503, 599])
def test_retryable_statuses(status: int) -> None:
    assert is_retryable_status(status) is True
@pytest.mark.parametrize("status", [200, 301, 400, 401, 403, 404, 499, 600])
def test_non_retryable_statuses(status: int) -> None:
    assert is_retryable_status(status) is False
# RETRY LOOP, STATUS CODES
def test_returns_immediately_on_success_without_waiting() -> None:
    waits: list[float] = []

    response = call_with_retry(make_call([200]), 5, 2.0, 60.0, sleep=waits.append)

    assert response.http_status == 200
    assert waits == []
def test_recovers_after_retryable_statuses() -> None:
    waits: list[float] = []

    response = call_with_retry(make_call([503, 503, 200]), 5, 2.0, 60.0, sleep=waits.append)

    assert response.http_status == 200
    assert len(waits) == 2
    assert 2.0 <= waits[0] <= 2.2
    assert 4.0 <= waits[1] <= 4.4
def test_429_is_retried() -> None:
    waits: list[float] = []

    response = call_with_retry(make_call([429, 200]), 5, 2.0, 60.0, sleep=waits.append)

    assert response.http_status == 200
    assert len(waits) == 1
def test_gives_up_after_max_retries_and_returns_last_response() -> None:
    waits: list[float] = []

    response = call_with_retry(make_call([503, 503, 503]), 2, 2.0, 60.0, sleep=waits.append)

    assert response.http_status == 503
    assert len(waits) == 2
@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_non_retryable_status_is_returned_without_retrying(status: int) -> None:
    waits: list[float] = []

    response = call_with_retry(make_call([status]), 5, 2.0, 60.0, sleep=waits.append)

    assert response.http_status == status
    assert waits == []
def test_zero_max_retries_means_a_single_attempt() -> None:
    waits: list[float] = []

    response = call_with_retry(make_call([503]), 0, 2.0, 60.0, sleep=waits.append)

    assert response.http_status == 503
    assert waits == []

# RETRY LOOP, EXCEPTIONS
def test_recovers_after_timeouts() -> None:
    waits: list[float] = []

    response = call_with_retry(
        make_call([TimeoutError(), TimeoutError(), 200]),
        5,
        2.0,
        60.0,
        retryable_exceptions=(TimeoutError,),
        sleep=waits.append,
    )

    assert response.http_status == 200
    assert len(waits) == 2
def test_timeout_is_raised_after_max_retries() -> None:
    waits: list[float] = []

    with pytest.raises(TimeoutError):
        call_with_retry(
            make_call([TimeoutError(), TimeoutError(), TimeoutError()]),
            2,
            2.0,
            60.0,
            retryable_exceptions=(TimeoutError,),
            sleep=waits.append,
        )

    assert len(waits) == 2
def test_exception_not_listed_as_retryable_is_raised_immediately() -> None:
    waits: list[float] = []

    with pytest.raises(ValueError):
        call_with_retry(make_call([ValueError("bad")]), 5, 2.0, 60.0, retryable_exceptions=(TimeoutError,), sleep=waits.append)

    assert waits == []
def test_exceptions_are_not_retried_by_default() -> None:
    with pytest.raises(TimeoutError):
        call_with_retry(make_call([TimeoutError(), 200]), 5, 2.0, 60.0, sleep=lambda _: None)