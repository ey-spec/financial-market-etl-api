import pytest
from pydantic import ValidationError

from etl.config import ProviderConfig, Settings


def make_provider(**overrides: object) -> ProviderConfig:
    data: dict[str, object] = {
        "api_key": "test-key",
        "base_url": "https://example.test",
        "per_minute_limit": 8,
        "batch_size": 8,
        "daily_credit_limit": 800,
        "pool_name": "test_pool",
    }
    data.update(overrides)
    return ProviderConfig.model_validate(data)
def test_valid_provider_builds_with_default_pause() -> None:
    provider = make_provider()

    assert provider.api_key.get_secret_value() == "test-key"
    assert provider.batch_pause_seconds == 60
def test_base_url_trailing_slash_is_removed() -> None:
    assert make_provider(base_url="https://example.test/").base_url == "https://example.test"
def test_pool_name_spaces_are_trimmed() -> None:
    assert make_provider(pool_name="  td_pool  ").pool_name == "td_pool"
@pytest.mark.parametrize("bad_key", ["", "   "])
def test_blank_api_key_fails_fast(bad_key: str) -> None:
    with pytest.raises(ValidationError, match="api_key"):
        make_provider(api_key=bad_key)
@pytest.mark.parametrize("bad_url", ["not-a-url", "ftp://example.test", ""])
def test_invalid_base_url_fails_fast(bad_url: str) -> None:
    with pytest.raises(ValidationError, match="base_url"):
        make_provider(base_url=bad_url)
@pytest.mark.parametrize("bad_name", ["", "   "])
def test_blank_pool_name_fails_fast(bad_name: str) -> None:
    with pytest.raises(ValidationError, match="pool_name"):
        make_provider(pool_name=bad_name)
@pytest.mark.parametrize("field", ["per_minute_limit", "batch_size", "batch_pause_seconds", "daily_credit_limit"])
@pytest.mark.parametrize("bad_value", [0, -1])
def test_non_positive_numbers_fail_fast(field: str, bad_value: int) -> None:
    with pytest.raises(ValidationError, match=field):
        make_provider(**{field: bad_value})
def test_batch_size_above_per_minute_limit_fails_fast() -> None:
    with pytest.raises(ValidationError, match="batch_size"):
        make_provider(per_minute_limit=8, batch_size=9)
def test_batch_size_equal_to_per_minute_limit_is_allowed() -> None:
    assert make_provider(per_minute_limit=8, batch_size=8).batch_size == 8
@pytest.mark.parametrize("field", ["per_minute_limit", "batch_size", "batch_pause_seconds", "daily_credit_limit"])
def test_non_numeric_field_fails_fast(field: str) -> None:
    with pytest.raises(ValidationError, match=field):
        make_provider(**{field: "banana"})
def test_empty_string_field_from_env_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDERS__EMPTY__API_KEY", "")
    monkeypatch.setenv("PROVIDERS__EMPTY__BASE_URL", "https://empty.test")
    monkeypatch.setenv("PROVIDERS__EMPTY__PER_MINUTE_LIMIT", "5")
    monkeypatch.setenv("PROVIDERS__EMPTY__BATCH_SIZE", "5")
    monkeypatch.setenv("PROVIDERS__EMPTY__DAILY_CREDIT_LIMIT", "20")
    monkeypatch.setenv("PROVIDERS__EMPTY__POOL_NAME", "empty_api")

    with pytest.raises(ValidationError, match="api_key"):
        Settings(_env_file=None)
def test_providers_load_from_nested_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__API_KEY", "nested-key")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BASE_URL", "https://api.twelvedata.com")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__PER_MINUTE_LIMIT", "8")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__BATCH_SIZE", "8")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__DAILY_CREDIT_LIMIT", "800")
    monkeypatch.setenv("PROVIDERS__TWELVEDATA__POOL_NAME", "twelvedata_api")

    settings = Settings(_env_file=None)

    assert settings.providers["twelvedata"].api_key.get_secret_value() == "nested-key"
    assert settings.providers["twelvedata"].daily_credit_limit == 800
def test_conftest_defines_two_providers() -> None:
    settings = Settings(_env_file=None)

    assert set(settings.providers) == {"twelvedata", "eodhd"}
    assert settings.providers["eodhd"].daily_credit_limit == 20