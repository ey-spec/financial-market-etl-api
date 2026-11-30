import pytest
from pydantic import ValidationError

from etl.config import Settings


# happy path of getting env variables
def test_loads_values_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL, MSFT,")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "30")
    monkeypatch.setenv("MAX_RETRIES", "5")
    monkeypatch.setenv("RETREY_BACKOFF_BASE_SECONDS", "2")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "60")
    
    monkeypatch.setenv("TWELVEDATA_PER_MINUTE_LIMIT", "8")
    monkeypatch.setenv("TWELVEDATA_BATCH_PAUSE_SECONDS", "60")
    monkeypatch.setenv("TWELVEDATA_DAILY_CREDIT_LIMIT", "800")
    
    monkeypatch.setenv("TWELVEDATA_BASE_URL", "https://example.test")

    settings = Settings(_env_file=None)

    assert settings.symbol_list == ["AAPL", "MSFT"]
    assert settings.start_date.isoformat() == "2024-01-01"
    assert settings.twelvedata_api_key.get_secret_value() == "test-key"
    assert settings.request_timeout_seconds == 30
    assert settings.max_retries == 5
    assert settings.retry_backoff_base_seconds == 2
    assert settings.retry_backoff_max_seconds == 60.0
    assert settings.twelvedata_per_minute_limit == 8
    assert settings.twelvedata_batch_pause_seconds == 60
    assert settings.twelvedata_daily_credit_limit == 800
    assert settings.twelvedata_base_url == "https://example.test"

# test the validation work or not by wait for a validation wrror when we setenv with arbitary values
def test_invalid_date_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "banana")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)    

# test the invalid timeout timeout to make sure the program stops instead of API request with invalid input
def test_invalid_request_timeout_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "soon")

    with pytest.raises(ValidationError, match="request_timeout_seconds"):
        Settings(_env_file=None)

# test the invalid timeout to make sure the program stops instead of API request with invalid input
def test_non_positive_request_timeout_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")

    with pytest.raises(ValidationError, match="request_timeout_seconds"):
        Settings(_env_file=None)

# test that the program uses actually the 30 seconds timeout (default one)
def test_uses_default_request_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    settings = Settings(_env_file=None)

    assert settings.request_timeout_seconds == 30
    
# test the negativ max retiries 
def test_negative_max_retries_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL, MSFT,")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("MAX_RETRIES", "-1")
    
    with pytest.raises(ValidationError, match="max_retries"):
        Settings(_env_file=None)
  
# test the default is 5
def test_uses_default_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")      
    
    settings = Settings(_env_file=None)
    assert settings.max_retries == 5
  
# test the negative backoff of retry
def test_non_positive_retry_backoff_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")  
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS" , "0")
    
    with pytest.raises(ValidationError, match="retry_backoff_base_seconds"):
        Settings(_env_file=None)
 
# test the per minute twelve data non positive number   
def test_non_positive_per_minute_limit_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_PER_MINUTE_LIMIT", "0")

    with pytest.raises(ValidationError, match="twelvedata_per_minute_limit"):
        Settings(_env_file=None) 
  
# test non positive time between request batches
def test_non_positive_batch_pause_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_BATCH_PAUSE_SECONDS", "0")

    with pytest.raises(ValidationError, match="twelvedata_batch_pause_seconds"):
        Settings(_env_file=None)
  
# test non positive credit limit
def test_non_positive_daily_credit_limit_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("TWELVEDATA_DAILY_CREDIT_LIMIT", "0")

    with pytest.raises(ValidationError, match="twelvedata_daily_credit_limit"):
        Settings(_env_file=None)
  
# test whether the maximum backoff retries seconds is less than the base seconds or no
def test_retry_backoff_maximum_must_not_be_less_than_base(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_BASE_SECONDS", "10")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "2")

    with pytest.raises(ValidationError, match="retry_backoff_max_seconds"):
        Settings(_env_file=None)
  
# test non positive validation to backoff max
def test_non_positive_retry_backoff_maximum_fails_fast(monkeypatch: pytest.MonkeyPatch,) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("RETRY_BACKOFF_MAX_SECONDS", "0")

    with pytest.raises(ValidationError, match="retry_backoff_max_seconds"):
        Settings(_env_file=None)
  
# test empty api key   
def test_empty_api_key_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    with pytest.raises(ValidationError, match="twelvedata_api_key"):
        Settings(_env_file=None)
  
# test invalid base url for API
def test_invalid_base_url_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWELVEDATA_API_KEY", "test-key")
    monkeypatch.setenv("TWELVEDATA_BASE_URL", "not-a-url")
    monkeypatch.setenv("SYMBOLS", "AAPL")
    monkeypatch.setenv("START_DATE", "2024-01-01")

    with pytest.raises(ValidationError, match="twelvedata_base_url"):
        Settings(_env_file=None)
