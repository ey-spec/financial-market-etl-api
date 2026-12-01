from datetime import time
from pathlib import Path

import pytest
from pydantic import ValidationError

from etl.config import Settings


# HAPPY path of getting env variables
def test_loads_values_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL, MSFT,")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "17")
    monkeypatch.setenv("MAX_RETRIES", "3")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "1.5")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "20")
    
    monkeypatch.setenv("TWELVEDATA_PER_MINUTE_LIMIT", "6")
    monkeypatch.setenv("TWELVEDATA_BATCH_SIZE", "5")
    monkeypatch.setenv("TWELVEDATA_BATCH_PAUSE_SECONDS", "45")
    monkeypatch.setenv("TWELVEDATA_DAILY_CREDIT_LIMIT", "700")
    
    
    monkeypatch.setenv("TWELVEDATA_BASE_URL", "https://example.test")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == ["AAPL", "MSFT"]
    assert settings.start_date.isoformat() == "2024-01-01"
    assert settings.twelvedata_api_key.get_secret_value() == "test-key"
    assert settings.request_timeout_seconds == 17
    assert settings.max_retries == 3
    assert settings.retry_backoff_base_seconds == 1.5
    assert settings.retry_backoff_max_seconds == 20.0
    assert settings.twelvedata_per_minute_limit == 6
    assert settings.twelvedata_batch_size == 5
    assert settings.twelvedata_batch_pause_seconds == 45
    assert settings.twelvedata_daily_credit_limit == 700
    assert settings.twelvedata_base_url == "https://example.test"

# WILL Settings get the real environment variables?
def test_loads_values_from_env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("TWELVEDATA_API_KEY", "SYMBOLS", "START_DATE"):
        monkeypatch.delenv(name, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "TWELVEDATA_API_KEY=file-key\n"
        "SYMBOLS=AAPL,MSFT\n"
        "START_DATE=2024-01-01\n"
    )

    settings = Settings(_env_file=env_file)

    assert settings.twelvedata_api_key.get_secret_value() == "file-key"
    assert settings.symbol_list == ["AAPL", "MSFT"]
    assert settings.start_date.isoformat() == "2024-01-01"

# WILL Unrelated environment variables will get ignored
def test_unknown_values_in_env_file_are_ignored(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("TWELVEDATA_API_KEY", "SYMBOLS", "START_DATE"):
        monkeypatch.delenv(name, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "TWELVEDATA_API_KEY=file-key\n"
        "SYMBOLS=AAPL\n"
        "START_DATE=2024-01-01\n"
        "SOMETHING_UNRELATED=hello\n"
    )

    settings = Settings(_env_file=env_file)

    assert settings.symbol_list == ["AAPL"]
    assert not hasattr(settings, "something_unrelated")

# DEFAULTS ARE USED ?
def test_uses_optional_setting_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.request_timeout_seconds == 30
    assert settings.max_retries == 5
    assert settings.retry_backoff_base_seconds == 2.0
    assert settings.retry_backoff_max_seconds == 60.0
    assert settings.twelvedata_per_minute_limit == 8
    assert settings.twelvedata_batch_pause_seconds == 60
    assert settings.twelvedata_daily_credit_limit == 800
    assert settings.twelvedata_batch_size == 8
    assert settings.default_provider == "twelvedata"
    assert settings.symbol_providers == ""
    assert settings.metric_window_short == 7
    assert settings.metric_window_long == 30
    assert settings.quality_invalid_rate_warn == 0.005
    assert settings.quality_invalid_rate_fail == 0.01
    assert settings.quality_missing_days_warn == 0.0
    assert settings.quality_missing_days_fail == 0.05
    assert settings.twelvedata_pool_name == "twelvedata_api"
    assert settings.eodhd_pool_name == "eodhd_api"

# TESTS OF API_KEY  
def test_missing_api_key_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.delenv("TWELVEDATA_API_KEY", raising=False)

    with pytest.raises(ValidationError, match="twelvedata_api_key"):
        Settings(_env_file=None)
def test_empty_api_key_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    with pytest.raises(ValidationError, match="twelvedata_api_key"):
        Settings(_env_file=None)
def test_whitespace_only_api_key_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "   ")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    with pytest.raises(ValidationError, match="twelvedata_api_key"):
        Settings(_env_file=None)
def test_api_key_is_not_leaked_in_repr_or_str(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "super-secret-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert "super-secret-key" not in repr(settings)
    assert "super-secret-key" not in str(settings)

# TESTS OF BASE_URL
def test_invalid_base_url_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_BASE_URL", "not-a-url")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    with pytest.raises(ValidationError, match="twelvedata_base_url"):
        Settings(_env_file=None)
def test_base_url_trailing_slash_is_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_BASE_URL", "https://example.test/")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.twelvedata_base_url == "https://example.test"
def test_empty_base_url_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_BASE_URL", "")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    with pytest.raises(ValidationError, match="twelvedata_base_url"):
        Settings(_env_file=None)        
@pytest.mark.parametrize("bad_url", ["ftp://example.test", "https://"])
def test_base_url_with_wrong_scheme_or_no_host_fails_fast(monkeypatch: pytest.MonkeyPatch, bad_url: str) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_BASE_URL", bad_url)
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    with pytest.raises(ValidationError, match="twelvedata_base_url"):
        Settings(_env_file=None)
def test_base_url_surrounding_spaces_are_trimmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_BASE_URL", "  https://example.test  ")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.twelvedata_base_url == "https://example.test"

# TESTS OF DATE
def test_invalid_date_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "banana")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)    
def test_missing_start_date_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.delenv("START_DATE", raising=False)

    with pytest.raises(ValidationError, match="start_date"):
        Settings(_env_file=None)

# TESTS OF SYMBOLS
def test_missing_symbols_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.delenv("SYMBOLS", raising=False)

    with pytest.raises(ValidationError, match="symbols"):
        Settings(_env_file=None)
def test_empty_symbol_list_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == []
def test_blank_symbol_entries_are_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL, ,MSFT,,  ")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == ["AAPL", "MSFT"]
def test_duplicate_symbols_are_removed_keeping_order(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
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
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL,MSFT")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.delenv("SYMBOL_PROVIDERS", raising=False)

    settings = Settings(_env_file=None)

    assert settings.provider_map == {"AAPL": "twelvedata", "MSFT": "twelvedata"}
def test_symbol_provider_override_is_applied(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL,COMI.EGX")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "COMI.EGX=eodhd")

    settings = Settings(_env_file=None)

    assert settings.provider_map == {"AAPL": "twelvedata", "COMI.EGX": "eodhd"}
def test_symbol_provider_override_tolerates_spaces_and_case(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL,COMI.EGX")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "  COMI.EGX = EODHD , ")

    settings = Settings(_env_file=None)

    assert settings.provider_map["COMI.EGX"] == "eodhd"
def test_invalid_default_provider_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("DEFAULT_PROVIDER", "banana")

    with pytest.raises(ValidationError, match="providers"):
        Settings(_env_file=None)
@pytest.mark.parametrize("bad_value", ["AAPL", "=eodhd", "AAPL="])
def test_malformed_symbol_providers_fails_fast(monkeypatch: pytest.MonkeyPatch, bad_value: str) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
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
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_PROVIDERS", "COMI.EGX=eodhd")

    with pytest.raises(ValidationError, match="symbol_providers"):
        Settings(_env_file=None)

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
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "soon")

    with pytest.raises(ValidationError, match="request_timeout_seconds"):
        Settings(_env_file=None)
def test_non_positive_request_timeout_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")

    with pytest.raises(ValidationError, match="request_timeout_seconds"):
        Settings(_env_file=None)
    
# TESTS OF MAX_RETRIES
def test_negative_max_retries_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL, MSFT,")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("MAX_RETRIES", "-1")
    
    with pytest.raises(ValidationError, match="max_retries"):
        Settings(_env_file=None)
def test_zero_max_retries_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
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
        ("TWELVEDATA_PER_MINUTE_LIMIT", "twelvedata_per_minute_limit"),
        ("TWELVEDATA_BATCH_PAUSE_SECONDS", "twelvedata_batch_pause_seconds"),
        ("TWELVEDATA_DAILY_CREDIT_LIMIT", "twelvedata_daily_credit_limit"),
        ("TWELVEDATA_BATCH_SIZE", "twelvedata_batch_size"),
        ("METRIC_WINDOW_SHORT", "metric_window_short"),
        ("METRIC_WINDOW_LONG", "metric_window_long"),
        ("QUALITY_INVALID_RATE_WARN", "quality_invalid_rate_warn"),
        ("QUALITY_INVALID_RATE_FAIL", "quality_invalid_rate_fail"),
        ("QUALITY_MISSING_DAYS_WARN", "quality_missing_days_warn"),
        ("QUALITY_MISSING_DAYS_FAIL", "quality_missing_days_fail"),
    ],
)
def test_non_numeric_value_fails_fast(monkeypatch: pytest.MonkeyPatch, env_name: str, field_name: str) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv(env_name, "banana")

    with pytest.raises(ValidationError, match=field_name):
        Settings(_env_file=None)
        
# TESTS OF RETRY_BACKOFF_BASE_SECONDS
def test_non_positive_retry_backoff_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")  
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS" , "0")
    
    with pytest.raises(ValidationError, match="retry_backoff_base_seconds"):
        Settings(_env_file=None)
 
# TESTS OF RETRY_BACKOFF_MAX_SECONDS
def test_retry_backoff_maximum_must_not_be_less_than_base(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "10")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "2")

    with pytest.raises(ValidationError, match="retry_backoff_max_seconds"):
        Settings(_env_file=None)
def test_non_positive_retry_backoff_maximum_fails_fast(monkeypatch: pytest.MonkeyPatch,) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "0")

    with pytest.raises(ValidationError, match="retry_backoff_max_seconds"):
        Settings(_env_file=None)
def test_retry_backoff_maximum_equal_to_base_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "5")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "5")

    settings = Settings(_env_file=None)

    assert settings.retry_backoff_base_seconds == 5.0
    assert settings.retry_backoff_max_seconds == 5.0

# TESTS OF TWELVEDATA_PER_MINUTE_LIMIT
def test_non_positive_per_minute_limit_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_PER_MINUTE_LIMIT", "0")

    with pytest.raises(ValidationError, match="twelvedata_per_minute_limit"):
        Settings(_env_file=None) 
def test_non_positive_daily_credit_limit_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_DAILY_CREDIT_LIMIT", "0")

    with pytest.raises(ValidationError, match="twelvedata_daily_credit_limit"):
        Settings(_env_file=None)
  
# TESTS OF TWELVEDATA_BATCH_PAUSE_SECONDS
def test_non_positive_batch_pause_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_BATCH_PAUSE_SECONDS", "0")

    with pytest.raises(ValidationError, match="twelvedata_batch_pause_seconds"):
        Settings(_env_file=None)

# TESTS OF TWELVEDATA_BATCH_SIZE
@pytest.mark.parametrize("bad_size", ["0", "-1"])
def test_non_positive_batch_size_fails_fast(monkeypatch: pytest.MonkeyPatch, bad_size: str) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_BATCH_SIZE", bad_size)

    with pytest.raises(ValidationError, match="twelvedata_batch_size"):
        Settings(_env_file=None)
def test_batch_size_above_per_minute_limit_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_PER_MINUTE_LIMIT", "8")
    monkeypatch.setenv("TWELVEDATA_BATCH_SIZE", "9")

    with pytest.raises(ValidationError, match="twelvedata_batch_size"):
        Settings(_env_file=None)
def test_batch_size_equal_to_per_minute_limit_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_PER_MINUTE_LIMIT", "8")
    monkeypatch.setenv("TWELVEDATA_BATCH_SIZE", "8")

    settings = Settings(_env_file=None)

    assert settings.twelvedata_batch_size == 8
        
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
def test_pool_name_spaces_are_trimmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_POOL_NAME", "  td_pool  ")

    settings = Settings(_env_file=None)

    assert settings.twelvedata_pool_name == "td_pool"
@pytest.mark.parametrize("env_name", ["TWELVEDATA_POOL_NAME", "EODHD_POOL_NAME"])
@pytest.mark.parametrize("bad_value", ["", "   "])
def test_blank_pool_name_fails_fast(monkeypatch: pytest.MonkeyPatch, env_name: str, bad_value: str) -> None:
    monkeypatch.setenv(env_name, bad_value)

    with pytest.raises(ValidationError, match=env_name.lower()):
        Settings(_env_file=None)
def test_same_pool_name_for_both_providers_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_POOL_NAME", "shared")
    monkeypatch.setenv("EODHD_POOL_NAME", "shared")

    with pytest.raises(ValidationError, match="must be different"):
        Settings(_env_file=None)   
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        