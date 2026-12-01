import os
from datetime import time
from pathlib import Path

import pytest
from pydantic import ValidationError

from etl.config import Settings


# HAPPY path of getting env variables
def test_loads_values_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL, MSFT,")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "17")
    monkeypatch.setenv("MAX_RETRIES", "3")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "1.5")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "20")

    monkeypatch.setenv("PROVIDERS__TWELVEDATA__PER_MINUTE_LIMIT", "6")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BATCH_SIZE", "5")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BATCH_PAUSE_SECONDS", "45")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__DAILY_CREDIT_LIMIT", "700")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BASE_URL", "https://example.test")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == ["AAPL", "MSFT"]
    assert settings.start_date.isoformat() == "2024-01-01"
    assert settings.request_timeout_seconds == 17
    assert settings.max_retries == 3
    assert settings.retry_backoff_base_seconds == 1.5
    assert settings.retry_backoff_max_seconds == 20.0
    assert settings.providers["twelvedata"].per_minute_limit == 6
    assert settings.providers["twelvedata"].batch_size == 5
    assert settings.providers["twelvedata"].batch_pause_seconds == 45
    assert settings.providers["twelvedata"].daily_credit_limit == 700
    assert settings.providers["twelvedata"].base_url == "https://example.test"

# WILL Settings get the real environment variables?
def test_loads_values_from_env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("SYMBOLS", "START_DATE", "SYMBOL_EXCHANGES", "EXCHANGE_SCHEDULES", "EXCHANGE_TRADING_DAYS"):
        monkeypatch.delenv(name, raising=False)
    for name in list(os.environ):
        if name.startswith("PROVIDERS__"):
            monkeypatch.delenv(name, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "SYMBOLS=AAPL,MSFT\n"
        "START_DATE=2024-01-01\n"
        "SYMBOL_EXCHANGES=AAPL=NASDAQ,MSFT=NASDAQ\n"
        "EXCHANGE_SCHEDULES=NASDAQ=America/New_York@16:00\n"
        "EXCHANGE_TRADING_DAYS=NASDAQ=MON-FRI\n"
        "PROVIDERS__TWELVEDATA__API_KEY=file-key\n"
        "PROVIDERS__TWELVEDATA__BASE_URL=https://api.twelvedata.com\n"
        "PROVIDERS__TWELVEDATA__PER_MINUTE_LIMIT=8\n"
        "PROVIDERS__TWELVEDATA__BATCH_SIZE=8\n"
        "PROVIDERS__TWELVEDATA__BATCH_PAUSE_SECONDS=60\n"
        "PROVIDERS__TWELVEDATA__DAILY_CREDIT_LIMIT=800\n"
        "PROVIDERS__TWELVEDATA__POOL_NAME=twelvedata_api\n"
    )

    settings = Settings(_env_file=env_file)

    assert settings.providers["twelvedata"].api_key.get_secret_value() == "file-key"
    assert settings.symbol_list == ["AAPL", "MSFT"]
    assert settings.start_date.isoformat() == "2024-01-01"

# WILL Unrelated environment variables will get ignored
def test_unknown_values_in_env_file_are_ignored(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("SYMBOLS", "START_DATE", "SYMBOL_EXCHANGES", "EXCHANGE_SCHEDULES", "EXCHANGE_TRADING_DAYS"):
        monkeypatch.delenv(name, raising=False)
    for name in list(os.environ):
        if name.startswith("PROVIDERS__"):
            monkeypatch.delenv(name, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "SYMBOLS=AAPL\n"
        "START_DATE=2024-01-01\n"
        "SYMBOL_EXCHANGES=AAPL=NASDAQ\n"
        "EXCHANGE_SCHEDULES=NASDAQ=America/New_York@16:00\n"
        "EXCHANGE_TRADING_DAYS=NASDAQ=MON-FRI\n"
        "SOMETHING_UNRELATED=hello\n"
        "PROVIDERS__TWELVEDATA__API_KEY=file-key\n"
        "PROVIDERS__TWELVEDATA__BASE_URL=https://api.twelvedata.com\n"
        "PROVIDERS__TWELVEDATA__PER_MINUTE_LIMIT=8\n"
        "PROVIDERS__TWELVEDATA__BATCH_SIZE=8\n"
        "PROVIDERS__TWELVEDATA__BATCH_PAUSE_SECONDS=60\n"
        "PROVIDERS__TWELVEDATA__DAILY_CREDIT_LIMIT=800\n"
        "PROVIDERS__TWELVEDATA__POOL_NAME=twelvedata_api\n"
    )

    settings = Settings(_env_file=env_file)

    assert settings.symbol_list == ["AAPL"]
    assert not hasattr(settings, "something_unrelated")

# DEFAULTS ARE USED ?
def test_uses_optional_setting_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.request_timeout_seconds == 30
    assert settings.max_retries == 5
    assert settings.retry_backoff_base_seconds == 2.0
    assert settings.retry_backoff_max_seconds == 60.0
    assert settings.default_provider == "twelvedata"
    assert settings.symbol_providers == ""
    assert settings.metric_window_short == 7
    assert settings.metric_window_long == 30
    assert settings.quality_invalid_rate_warn == 0.005
    assert settings.quality_invalid_rate_fail == 0.01
    assert settings.quality_missing_days_warn == 0.0
    assert settings.quality_missing_days_fail == 0.05
    assert settings.providers["twelvedata"].pool_name == "twelvedata_api"
    assert settings.providers["eodhd"].pool_name == "eodhd_api"
    assert settings.providers["twelvedata"].batch_pause_seconds == 60

# SECRET LEAK
def test_api_key_is_not_leaked_in_repr_or_str(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__API_KEY", "super-secret-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert "super-secret-key" not in repr(settings)
    assert "super-secret-key" not in str(settings)

# TESTS OF DATE
def test_invalid_date_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "banana")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
def test_missing_start_date_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.delenv("START_DATE", raising=False)

    with pytest.raises(ValidationError, match="start_date"):
        Settings(_env_file=None)

# TESTS OF SYMBOLS
def test_missing_symbols_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.delenv("SYMBOLS", raising=False)

    with pytest.raises(ValidationError, match="symbols"):
        Settings(_env_file=None)
def test_empty_symbol_list_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == []
def test_blank_symbol_entries_are_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL, ,MSFT,,  ")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == ["AAPL", "MSFT"]
def test_duplicate_symbols_are_removed_keeping_order(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,MSFT,AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == ["AAPL", "MSFT"]

# TESTS OF EXCHANGE_SCHEDULES
def test_schedule_map_parses_timezone_and_close_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,COMI.EGX")

    settings = Settings(_env_file=None)

    assert settings.schedule_map["NASDAQ"].timezone.key == "America/New_York"
    assert settings.schedule_map["NASDAQ"].close_time == time(16, 0)
    assert settings.schedule_map["EGX"].timezone.key == "Africa/Cairo"
    assert settings.schedule_map["EGX"].close_time == time(14, 30)
def test_extra_schedules_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")

    settings = Settings(_env_file=None)

    assert "EGX" in settings.schedule_map
def test_schedule_entries_tolerate_spaces_and_case(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("EXCHANGE_SCHEDULES", "  nasdaq = America/New_York @ 16:00 , ")

    settings = Settings(_env_file=None)

    assert settings.schedule_map["NASDAQ"].close_time == time(16, 0)
def test_exchange_without_schedule_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("EXCHANGE_SCHEDULES", "EGX=Africa/Cairo@14:30")

    with pytest.raises(ValidationError, match="exchange_schedules"):
        Settings(_env_file=None)
@pytest.mark.parametrize(
    "bad_value",
    ["NASDAQ", "NASDAQ=America/New_York", "=America/New_York@16:00", "NASDAQ=Mars/Base@16:00", "NASDAQ=America/New_York@25:00", "NASDAQ=America/New_York@banana"],
)
def test_malformed_exchange_schedules_fails_fast(monkeypatch: pytest.MonkeyPatch, bad_value: str) -> None:
    monkeypatch.setenv("EXCHANGE_SCHEDULES", bad_value)

    with pytest.raises(ValidationError, match="exchange_schedules"):
        Settings(_env_file=None)

# TESTS OF PROVIDERS
def test_every_symbol_uses_default_provider_when_no_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,MSFT")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.delenv("SYMBOL_PROVIDERS", raising=False)

    settings = Settings(_env_file=None)

    assert settings.provider_map == {"AAPL": "twelvedata", "MSFT": "twelvedata"}
def test_symbol_provider_override_is_applied(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,COMI.EGX")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "COMI.EGX=eodhd")

    settings = Settings(_env_file=None)

    assert settings.provider_map == {"AAPL": "twelvedata", "COMI.EGX": "eodhd"}
def test_symbol_provider_override_tolerates_spaces_and_case(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,COMI.EGX")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "  COMI.EGX = EODHD , ")

    settings = Settings(_env_file=None)

    assert settings.provider_map["COMI.EGX"] == "eodhd"
def test_invalid_default_provider_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("DEFAULT_PROVIDER", "banana")

    with pytest.raises(ValidationError, match="providers"):
        Settings(_env_file=None)
@pytest.mark.parametrize("bad_value", ["AAPL", "=eodhd", "AAPL="])
def test_malformed_symbol_providers_fails_fast(monkeypatch: pytest.MonkeyPatch, bad_value: str) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_PROVIDERS", bad_value)

    with pytest.raises(ValidationError, match="symbol_providers"):
        Settings(_env_file=None)
def test_symbol_provider_that_is_not_configured_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "AAPL=yahoo")

    with pytest.raises(ValidationError, match="providers"):
        Settings(_env_file=None)
def test_symbol_provider_for_unlisted_symbol_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "COMI.EGX=eodhd")

    with pytest.raises(ValidationError, match="symbol_providers"):
        Settings(_env_file=None)
def test_empty_providers_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("PROVIDERS__"):
            monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValidationError, match="at least one provider"):
        Settings(_env_file=None)
def test_default_provider_not_in_providers_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEFAULT_PROVIDER", "yahoo")

    with pytest.raises(ValidationError, match="default_provider"):
        Settings(_env_file=None)
def test_adding_a_third_provider_needs_only_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDERS__POLYGON__API_KEY", "polygon-key")
    monkeypatch.setenv("PROVIDERS__POLYGON__BASE_URL", "https://polygon.test")
    monkeypatch.setenv("PROVIDERS__POLYGON__PER_MINUTE_LIMIT", "5")
    monkeypatch.setenv("PROVIDERS__POLYGON__BATCH_SIZE", "5")
    monkeypatch.setenv("PROVIDERS__POLYGON__DAILY_CREDIT_LIMIT", "100")
    monkeypatch.setenv("PROVIDERS__POLYGON__POOL_NAME", "polygon_api")
    monkeypatch.setenv("SYMBOLS", "AAPL, PolygonSym")
    monkeypatch.setenv("SYMBOL_EXCHANGES", "AAPL=NASDAQ, MSFT=NASDAQ, COMI.EGX=EGX, PolygonSym=EGX")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "PolygonSym=polygon")

    settings = Settings(_env_file=None)

    assert settings.providers["polygon"].api_key.get_secret_value() == "polygon-key"
    assert settings.provider_map["PolygonSym"] == "polygon"
    assert settings.pool_map["polygon"] == "polygon_api"
def test_provider_names_are_normalized_to_lowercase(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDERS__Polygon__API_KEY", "polygon-key")
    monkeypatch.setenv("PROVIDERS__PoLyGoN__BASE_URL", "https://polygon.test")
    monkeypatch.setenv("PROVIDERS__POLYGON__PER_MINUTE_LIMIT", "5")
    monkeypatch.setenv("PROVIDERS__POLYGON__BATCH_SIZE", "5")
    monkeypatch.setenv("PROVIDERS__POLYGON__DAILY_CREDIT_LIMIT", "100")
    monkeypatch.setenv("PROVIDERS__POLYGON__POOL_NAME", "polygon_api")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "AAPL=PoLyGoN")

    settings = Settings(_env_file=None)

    assert "polygon" in settings.providers
    assert settings.provider_map["AAPL"] == "polygon"

# TESTS OF SYMBOL_EXCHANGES
def test_exchange_map_returns_exchange_for_each_symbol(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,COMI.EGX")

    settings = Settings(_env_file=None)

    assert settings.exchange_map == {"AAPL": "NASDAQ", "COMI.EGX": "EGX"}
def test_extra_exchange_entries_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")

    settings = Settings(_env_file=None)

    assert settings.exchange_map == {"AAPL": "NASDAQ"}
def test_exchange_entries_tolerate_spaces_and_case(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("SYMBOL_EXCHANGES", "  AAPL = nasdaq , ")

    settings = Settings(_env_file=None)

    assert settings.exchange_map["AAPL"] == "NASDAQ"
def test_symbol_without_exchange_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,TSLA")

    with pytest.raises(ValidationError, match="symbol_exchanges"):
        Settings(_env_file=None)
@pytest.mark.parametrize("bad_value", ["AAPL", "=NASDAQ", "AAPL="])
def test_malformed_symbol_exchanges_fails_fast(monkeypatch: pytest.MonkeyPatch, bad_value: str) -> None:
    monkeypatch.setenv("SYMBOL_EXCHANGES", bad_value)

    with pytest.raises(ValidationError, match="symbol_exchanges"):
        Settings(_env_file=None)

# TESTS OF TIMEOUT
def test_invalid_request_timeout_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "soon")

    with pytest.raises(ValidationError, match="request_timeout_seconds"):
        Settings(_env_file=None)
def test_non_positive_request_timeout_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")

    with pytest.raises(ValidationError, match="request_timeout_seconds"):
        Settings(_env_file=None)

# TESTS OF MAX_RETRIES
def test_negative_max_retries_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL, MSFT,")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("MAX_RETRIES", "-1")

    with pytest.raises(ValidationError, match="max_retries"):
        Settings(_env_file=None)
def test_zero_max_retries_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("MAX_RETRIES", "0")

    settings = Settings(_env_file=None)

    assert settings.max_retries == 0
@pytest.mark.parametrize(
    ("env_name", "field_name"),
    [
        ("MAX_RETRIES", "max_retries"),
        ("RETRY_BACKOFF_BASE_SECONDS", "retry_backoff_base_seconds"),
        ("RETRY_BACKOFF_MAX_SECONDS", "retry_backoff_max_seconds"),
        ("METRIC_WINDOW_SHORT", "metric_window_short"),
        ("METRIC_WINDOW_LONG", "metric_window_long"),
        ("QUALITY_INVALID_RATE_WARN", "quality_invalid_rate_warn"),
        ("QUALITY_INVALID_RATE_FAIL", "quality_invalid_rate_fail"),
        ("QUALITY_MISSING_DAYS_WARN", "quality_missing_days_warn"),
        ("QUALITY_MISSING_DAYS_FAIL", "quality_missing_days_fail"),
    ],
)
def test_non_numeric_value_fails_fast(monkeypatch: pytest.MonkeyPatch, env_name: str, field_name: str) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv(env_name, "banana")

    with pytest.raises(ValidationError, match=field_name):
        Settings(_env_file=None)

# TESTS OF RETRY_BACKOFF_BASE_SECONDS
def test_non_positive_retry_backoff_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "0")

    with pytest.raises(ValidationError, match="retry_backoff_base_seconds"):
        Settings(_env_file=None)

# TESTS OF RETRY_BACKOFF_MAX_SECONDS
def test_retry_backoff_maximum_must_not_be_less_than_base(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "10")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "2")

    with pytest.raises(ValidationError, match="retry_backoff_max_seconds"):
        Settings(_env_file=None)
def test_non_positive_retry_backoff_maximum_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "0")

    with pytest.raises(ValidationError, match="retry_backoff_max_seconds"):
        Settings(_env_file=None)
def test_retry_backoff_maximum_equal_to_base_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "5")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "5")

    settings = Settings(_env_file=None)

    assert settings.retry_backoff_base_seconds == 5.0
    assert settings.retry_backoff_max_seconds == 5.0

# TESTS OF EXCHANGE_TRADING_DAYS
def test_trading_days_map_parses_ranges(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL,COMI.EGX")

    settings = Settings(_env_file=None)

    assert settings.trading_days_map["NASDAQ"] == frozenset({0, 1, 2, 3, 4})
    assert settings.trading_days_map["EGX"] == frozenset({6, 0, 1, 2, 3})
def test_single_day_range_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("EXCHANGE_TRADING_DAYS", "NASDAQ=MON")

    settings = Settings(_env_file=None)

    assert settings.trading_days_map["NASDAQ"] == frozenset({0})
def test_trading_days_tolerate_spaces_and_case(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("EXCHANGE_TRADING_DAYS", "  nasdaq = mon - fri , ")

    settings = Settings(_env_file=None)

    assert settings.trading_days_map["NASDAQ"] == frozenset({0, 1, 2, 3, 4})
def test_exchange_without_trading_days_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("EXCHANGE_TRADING_DAYS", "EGX=SUN-THU")

    with pytest.raises(ValidationError, match="exchange_trading_days"):
        Settings(_env_file=None)
@pytest.mark.parametrize("bad_value", ["NASDAQ", "NASDAQ=", "=MON-FRI", "NASDAQ=FUNDAY", "NASDAQ=MON-", "NASDAQ=MON-XYZ"])
def test_malformed_exchange_trading_days_fails_fast(monkeypatch: pytest.MonkeyPatch, bad_value: str) -> None:
    monkeypatch.setenv("EXCHANGE_TRADING_DAYS", bad_value)

    with pytest.raises(ValidationError, match="exchange_trading_days"):
        Settings(_env_file=None)

# TESTS OF METRIC WINDOWS
def test_lookback_rows_is_long_window_plus_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("METRIC_WINDOW_SHORT", "5")
    monkeypatch.setenv("METRIC_WINDOW_LONG", "20")

    settings = Settings(_env_file=None)

    assert settings.lookback_rows == 21
def test_lookback_rows_default_is_31() -> None:
    settings = Settings(_env_file=None)

    assert settings.lookback_rows == 31
@pytest.mark.parametrize("env_name", ["METRIC_WINDOW_SHORT", "METRIC_WINDOW_LONG"])
@pytest.mark.parametrize("bad_value", ["0", "-1"])
def test_non_positive_metric_window_fails_fast(monkeypatch: pytest.MonkeyPatch, env_name: str, bad_value: str) -> None:
    monkeypatch.setenv(env_name, bad_value)

    with pytest.raises(ValidationError, match=env_name.lower()):
        Settings(_env_file=None)
@pytest.mark.parametrize(("short", "long"), [("30", "30"), ("40", "30")])
def test_short_window_must_be_smaller_than_long(monkeypatch: pytest.MonkeyPatch, short: str, long: str) -> None:
    monkeypatch.setenv("METRIC_WINDOW_SHORT", short)
    monkeypatch.setenv("METRIC_WINDOW_LONG", long)

    with pytest.raises(ValidationError, match="metric_window_short"):
        Settings(_env_file=None)

# TESTS OF QUALITY THRESHOLDS
@pytest.mark.parametrize(
    "env_name",
    ["QUALITY_INVALID_RATE_WARN", "QUALITY_INVALID_RATE_FAIL", "QUALITY_MISSING_DAYS_WARN", "QUALITY_MISSING_DAYS_FAIL"],
)
@pytest.mark.parametrize("bad_value", ["-0.1", "1.5"])
def test_quality_threshold_out_of_range_fails_fast(monkeypatch: pytest.MonkeyPatch, env_name: str, bad_value: str) -> None:
    monkeypatch.setenv(env_name, bad_value)

    with pytest.raises(ValidationError, match=env_name.lower()):
        Settings(_env_file=None)
@pytest.mark.parametrize(
    ("warn_name", "fail_name"),
    [
        ("QUALITY_INVALID_RATE_WARN", "QUALITY_INVALID_RATE_FAIL"),
        ("QUALITY_MISSING_DAYS_WARN", "QUALITY_MISSING_DAYS_FAIL"),
    ],
)
def test_warn_above_fail_fails_fast(monkeypatch: pytest.MonkeyPatch, warn_name: str, fail_name: str) -> None:
    monkeypatch.setenv(warn_name, "0.5")
    monkeypatch.setenv(fail_name, "0.1")

    with pytest.raises(ValidationError, match=warn_name.lower()):
        Settings(_env_file=None)
def test_warn_equal_to_fail_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QUALITY_INVALID_RATE_WARN", "0.02")
    monkeypatch.setenv("QUALITY_INVALID_RATE_FAIL", "0.02")

    settings = Settings(_env_file=None)

    assert settings.quality_invalid_rate_warn == settings.quality_invalid_rate_fail
def test_quality_thresholds_accept_boundary_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QUALITY_MISSING_DAYS_WARN", "0")
    monkeypatch.setenv("QUALITY_MISSING_DAYS_FAIL", "1")

    settings = Settings(_env_file=None)

    assert settings.quality_missing_days_warn == 0.0
    assert settings.quality_missing_days_fail == 1.0

# TESTS OF POOL NAMES
def test_pool_map_comes_from_providers() -> None:
    settings = Settings(_env_file=None)

    assert settings.pool_map == {"twelvedata": "twelvedata_api", "eodhd": "eodhd_api"}
def test_two_providers_sharing_a_pool_name_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDERS__EODHD__POOL_NAME", "twelvedata_api")

    with pytest.raises(ValidationError, match="pool_name"):
        Settings(_env_file=None)
