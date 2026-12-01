import os

import pytest


@pytest.fixture(autouse=True)
def base_valid_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    # Values that make Settings valid. Each test overrides only what it is testing.
    monkeypatch.setenv("SYMBOLS", "AAPL,MSFT,COMI.EGX")
    monkeypatch.setenv("START_DATE", "2024-01-01")
    monkeypatch.setenv("SYMBOL_EXCHANGES", "AAPL=NASDAQ,MSFT=NASDAQ,COMI.EGX=EGX")
    monkeypatch.setenv("EXCHANGE_SCHEDULES", "NASDAQ=America/New_York@16:00,EGX=Africa/Cairo@14:30")
    monkeypatch.setenv("EXCHANGE_TRADING_DAYS", "NASDAQ=MON-FRI,EGX=SUN-THU")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__API_KEY", "test-key")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BASE_URL", "https://api.twelvedata.com")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__PER_MINUTE_LIMIT", "8")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BATCH_SIZE", "8")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BATCH_PAUSE_SECONDS", "60")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__DAILY_CREDIT_LIMIT", "800")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__POOL_NAME", "twelvedata_api")
    monkeypatch.setenv("PROVIDERS__EODHD__API_KEY", "test-eodhd-key")
    monkeypatch.setenv("PROVIDERS__EODHD__BASE_URL", "https://eodhd.test")
    monkeypatch.setenv("PROVIDERS__EODHD__PER_MINUTE_LIMIT", "5")
    monkeypatch.setenv("PROVIDERS__EODHD__BATCH_SIZE", "5")
    monkeypatch.setenv("PROVIDERS__EODHD__DAILY_CREDIT_LIMIT", "20")
    monkeypatch.setenv("PROVIDERS__EODHD__POOL_NAME", "eodhd_api")
    # Optional settings: remove them so a value on your machine can't change a test result
    for name in ("DEFAULT_PROVIDER", "SYMBOL_PROVIDERS"):
        monkeypatch.delenv(name, raising=False)
    # Safety net: delete any PROVIDERS__* variable that exists on this machine but is not set by the fixture,
    # so a developer's own provider configuration cannot leak extra providers into the tests.
    managed = {name.upper() for name in os.environ if name.startswith("PROVIDERS__")}
    expected = {
        "PROVIDERS__TWELVEDATA__API_KEY",
        "PROVIDERS__TWELVEDATA__BASE_URL",
        "PROVIDERS__TWELVEDATA__PER_MINUTE_LIMIT",
        "PROVIDERS__TWELVEDATA__BATCH_SIZE",
        "PROVIDERS__TWELVEDATA__BATCH_PAUSE_SECONDS",
        "PROVIDERS__TWELVEDATA__DAILY_CREDIT_LIMIT",
        "PROVIDERS__TWELVEDATA__POOL_NAME",
        "PROVIDERS__EODHD__API_KEY",
        "PROVIDERS__EODHD__BASE_URL",
        "PROVIDERS__EODHD__PER_MINUTE_LIMIT",
        "PROVIDERS__EODHD__BATCH_SIZE",
        "PROVIDERS__EODHD__DAILY_CREDIT_LIMIT",
        "PROVIDERS__EODHD__POOL_NAME",
    }
    for name in sorted(managed - expected):
        monkeypatch.delenv(name, raising=False)
