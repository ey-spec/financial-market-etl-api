from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from etl.config import ExchangeSchedule, ProviderConfig
from etl.extract.dates import (
    DateChunk,
    exchange_today,
    has_preliminary_bar,
    resolve_fetch_range,
    split_date_chunks,
    validate_ingestion_params,
)
from etl.extract.planning import order_symbols, plan_batches


def test_validate_ingestion_params_rules() -> None:
    today = date(2024, 6, 10)
    configured = ["AAPL", "MSFT"]

    assert validate_ingestion_params(["AAPL"], configured, None, None, today) is None
    assert validate_ingestion_params(["AAPL"], configured, date(2024, 1, 1), date(2024, 6, 10), today) == (
        date(2024, 1, 1),
        date(2024, 6, 10),
    )

    with pytest.raises(ValueError, match="At least one symbol"):
        validate_ingestion_params([], configured, None, None, today)
    with pytest.raises(ValueError, match="not configured"):
        validate_ingestion_params(["NVDA"], configured, None, None, today)
    with pytest.raises(ValueError, match="both be provided"):
        validate_ingestion_params(["AAPL"], configured, date(2024, 1, 1), None, today)
    with pytest.raises(ValueError, match="must not be after"):
        validate_ingestion_params(["AAPL"], configured, date(2024, 6, 5), date(2024, 6, 1), today)
    with pytest.raises(ValueError, match="in the future"):
        validate_ingestion_params(["AAPL"], configured, date(2024, 6, 1), date(2024, 6, 11), today)


def test_resolve_fetch_range_and_split_chunks() -> None:
    assert resolve_fetch_range(watermark=None, configured_start_date=date(2024, 1, 1), today=date(2024, 1, 5)) == DateChunk(
        date(2024, 1, 1), date(2024, 1, 5)
    )
    assert resolve_fetch_range(watermark=date(2024, 1, 4), configured_start_date=date(2024, 1, 1), today=date(2024, 1, 5)) == DateChunk(
        date(2024, 1, 5), date(2024, 1, 5)
    )
    assert resolve_fetch_range(watermark=date(2024, 1, 5), configured_start_date=date(2024, 1, 1), today=date(2024, 1, 5)) is None

    chunks = split_date_chunks(date(2024, 1, 1), date(2024, 1, 10), max_days=4)
    assert chunks == [
        DateChunk(date(2024, 1, 1), date(2024, 1, 4)),
        DateChunk(date(2024, 1, 5), date(2024, 1, 8)),
        DateChunk(date(2024, 1, 9), date(2024, 1, 10)),
    ]


def test_has_preliminary_bar_and_exchange_today() -> None:
    nasdaq = ExchangeSchedule(timezone=ZoneInfo("America/New_York"), close_time=time(16, 0))
    trading = {0, 1, 2, 3, 4}  # MON-FRI

    # 2024-06-10 is Monday; 15:00 NY is 19:00 UTC (before 16:00 close)
    before_close = datetime(2024, 6, 10, 19, 0, tzinfo=UTC)
    assert exchange_today(nasdaq, before_close) == date(2024, 6, 10)
    assert has_preliminary_bar([date(2024, 6, 10)], nasdaq, trading, before_close) is True

    # 16:30 NY is 20:30 UTC (after close)
    after_close = datetime(2024, 6, 10, 20, 30, tzinfo=UTC)
    assert has_preliminary_bar([date(2024, 6, 10)], nasdaq, trading, after_close) is False

    # 2024-06-08 is Saturday (non-trading)
    weekend = datetime(2024, 6, 8, 15, 0, tzinfo=UTC)
    assert has_preliminary_bar([date(2024, 6, 8)], nasdaq, trading, weekend) is False


def test_order_symbols_and_plan_batches_priority() -> None:
    symbols = ["AAPL", "MSFT", "GOOG", "NVDA", "COMI.EGX"]
    watermarks = {
        "AAPL": date(2024, 6, 5),
        "MSFT": date(2024, 6, 3),
        "COMI.EGX": date(2024, 6, 4),
    }
    previous = {"NVDA": "deferred", "AAPL": "success"}

    ordered = order_symbols(symbols, watermarks, previous)
    # deferred (NVDA) -> no watermark (GOOG) -> oldest watermark (MSFT < COMI.EGX < AAPL)
    assert ordered == ["NVDA", "GOOG", "MSFT", "COMI.EGX", "AAPL"]

    td = ProviderConfig(api_key="k", base_url="https://td.test", per_minute_limit=8, batch_size=2, daily_credit_limit=800, pool_name="td")
    eo = ProviderConfig(api_key="k2", base_url="https://eo.test", per_minute_limit=5, batch_size=5, daily_credit_limit=20, pool_name="eo")
    batches = plan_batches(
        symbols,
        {"NVDA": "twelvedata", "GOOG": "twelvedata", "MSFT": "twelvedata", "AAPL": "twelvedata", "COMI.EGX": "eodhd"},
        {"twelvedata": td, "eodhd": eo},
        watermarks,
        previous,
    )
    assert [(b.batch_no, b.provider, b.symbols) for b in batches] == [
        (1, "twelvedata", ("NVDA", "GOOG")),
        (2, "twelvedata", ("MSFT", "AAPL")),
        (3, "eodhd", ("COMI.EGX",)),
    ]
