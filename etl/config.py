from dataclasses import dataclass
from datetime import date, time
from typing import Self
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = str
DAY_NUMBERS = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}
# plain container that holds one exchange's schedule, so the rest of the code gets a typed object instead of a raw string
@dataclass(frozen=True)
class ExchangeSchedule:
    timezone: ZoneInfo
    close_time: time

class ProviderConfig(BaseModel):
    api_key: SecretStr
    base_url: str
    per_minute_limit: int = Field(gt=0)
    batch_size: int = Field(gt=0)
    batch_pause_seconds: int = Field(default=60, gt=0)
    daily_credit_limit: int = Field(gt=0)
    pool_name: str

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("api_key must not be empty")
        return value

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        cleaned_value = value.strip()
        parsed_url = urlparse(cleaned_value)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("base_url must be a valid HTTP or HTTPS URL")
        return cleaned_value.rstrip("/")

    @field_validator("pool_name")
    @classmethod
    def validate_pool_name(cls, value: str) -> str:
        cleaned_value = value.strip()
        if not cleaned_value:
            raise ValueError("pool_name must not be empty")
        return cleaned_value

    @model_validator(mode="after")
    def validate_batch_size_fits_rate_limit(self) -> Self:
        if self.batch_size > self.per_minute_limit:
            raise ValueError("batch_size must not exceed per_minute_limit")
        return self

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_nested_delimiter="__")
    providers: dict[str, ProviderConfig] = Field(default_factory=dict)    
    default_provider: str = "twelvedata"
    symbol_providers: str=""
    symbol_exchanges: str = ""
    exchange_schedules: str = ""   
    exchange_trading_days: str = ""
    
    twelvedata_api_key: SecretStr
    
    twelvedata_base_url: str = "https://api.twelvedata.com"
    
    symbols: str
    start_date: date
    
    request_timeout_seconds: int = Field(default=30 , gt=0) 
    max_retries: int = Field(default=5, ge=0)
    
    retry_backoff_base_seconds : float = Field(default=2.0, gt=0)
    retry_backoff_max_seconds: float = Field(default=60.0, gt=0)
    
    twelvedata_per_minute_limit: int = Field(default=8, gt=0)
    twelvedata_batch_size: int = Field(default=8, gt=0)
    twelvedata_batch_pause_seconds: int = Field(default=60, gt=0)
    twelvedata_daily_credit_limit: int = Field(default=800, gt=0)

    metric_window_short: int = Field(default=7, gt=0)
    metric_window_long: int = Field(default=30, gt=0)
    
    quality_invalid_rate_warn: float = Field(default=0.005, ge=0, le=1)
    quality_invalid_rate_fail: float = Field(default=0.01, ge=0, le=1)
    quality_missing_days_warn: float = Field(default=0.0, ge=0, le=1)
    quality_missing_days_fail: float = Field(default=0.05, ge=0, le=1)
    
    twelvedata_pool_name: str = "twelvedata_api"
    eodhd_pool_name: str = "eodhd_api"

    @property
    def symbol_list(self) -> list[str]:
        cleaned = [s.strip() for s in self.symbols.split(",") if s.strip()]
        return list(dict.fromkeys(cleaned))
    @property
    def provider_map(self) -> dict[str, Provider]:
        overrides = self._parse_symbol_providers()
        return {symbol: overrides.get(symbol, self.default_provider) for symbol in self.symbol_list}  
    @property
    def exchange_map(self) -> dict[str, str]:
        parsed = self._parse_symbol_exchanges()
        return {symbol: parsed[symbol] for symbol in self.symbol_list}    
    @property
    def schedule_map(self) -> dict[str, ExchangeSchedule]:
        return self._parse_exchange_schedules()
    @property
    def trading_days_map(self) -> dict[str, frozenset[int]]:
        return self._parse_trading_days()
    @property
    def lookback_rows(self) -> int:
        return self.metric_window_long + 1
    @property
    def pool_map(self) -> dict[str, str]:
        return {name: config.pool_name for name, config in self.providers.items()}
        
    def _parse_symbol_exchanges(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for item in self.symbol_exchanges.split(","):
            item = item.strip()
            if not item:
                continue
            symbol, separator, exchange = item.partition("=")
            symbol, exchange = symbol.strip(), exchange.strip().upper()
            if not separator or not symbol or not exchange:
                raise ValueError(f"symbol_exchanges entry '{item}' must look like SYMBOL=EXCHANGE")
            result[symbol] = exchange
        return result

    def _parse_symbol_providers(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for item in self.symbol_providers.split(","):
            item = item.strip()
            if not item:
                continue
            symbol, separator, provider = item.partition("=")
            symbol, provider = symbol.strip(), provider.strip().lower()
            if not separator or not symbol or not provider:
                raise ValueError(f"symbol_providers entry '{item}' must look like SYMBOL=provider")
            result[symbol] = provider
        return result
    
    def _parse_exchange_schedules(self) -> dict[str, ExchangeSchedule]:
        result: dict[str, ExchangeSchedule] = {}
        for item in self.exchange_schedules.split(","):
            item = item.strip()
            if not item:
                continue
            exchange, separator, rest = item.partition("=")
            exchange = exchange.strip().upper()
            timezone_name, at_sign, close_text = rest.partition("@")
            timezone_name, close_text = timezone_name.strip(), close_text.strip()
            if not separator or not exchange or not at_sign:
                raise ValueError(f"exchange_schedules entry '{item}' must look like EXCHANGE=Timezone@HH:MM")
            try:
                zone = ZoneInfo(timezone_name)
            except (ZoneInfoNotFoundError, ValueError) as error:
                raise ValueError(f"exchange_schedules has unknown timezone '{timezone_name}' for {exchange}") from error
            try:
                close_time = time.fromisoformat(close_text)
            except ValueError as error:
                raise ValueError(f"exchange_schedules has invalid close time '{close_text}' for {exchange}") from error
            result[exchange] = ExchangeSchedule(timezone=zone, close_time=close_time)
        return result

    def _parse_trading_days(self) -> dict[str, frozenset[int]]:
        result: dict[str, frozenset[int]] = {}
        for item in self.exchange_trading_days.split(","):
            item = item.strip()
            if not item:
                continue
            exchange, separator, days_text = item.partition("=")
            exchange, days_text = exchange.strip().upper(), days_text.strip().upper()
            if not separator or not exchange or not days_text:
                raise ValueError(f"exchange_trading_days entry '{item}' must look like EXCHANGE=MON-FRI")
            start_text, dash, end_text = days_text.partition("-")
            start_text, end_text = start_text.strip(), end_text.strip()
            if start_text not in DAY_NUMBERS or (dash and end_text not in DAY_NUMBERS):
                raise ValueError(f"exchange_trading_days has an unknown day in '{item}' (use MON, TUE, WED, THU, FRI, SAT, SUN)")
            start = DAY_NUMBERS[start_text]
            end = DAY_NUMBERS[end_text] if dash else start
            days: set[int] = set()
            current = start
            while True:
                days.add(current)
                if current == end:
                    break
                current = (current + 1) % 7
            result[exchange] = frozenset(days)
        return result

    @field_validator("twelvedata_api_key")
    @classmethod
    def validate_twelve_data_api_key(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("twelvedata_api_key must not be empty")
        return value
    
    @field_validator("twelvedata_base_url")
    @classmethod
    def validate_twelvedata_base_url(cls, value: str) -> str:
        cleaned_value = value.strip()
        parsed_url = urlparse(cleaned_value)
        # urlparse separates a URL into parts. scheme is http or https; netloc is the domain, such as api.twelvedata.com.
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("twelvedata_base_url must be a valid HTTP or HTTPS URL")
        return cleaned_value.rstrip("/")
    
    @field_validator("twelvedata_pool_name", "eodhd_pool_name")
    @classmethod
    def validate_pool_name(cls, value: str) -> str:
        cleaned_value = value.strip()
        if not cleaned_value:
            raise ValueError("pool names must not be empty")
        return cleaned_value
    
    @model_validator(mode="after")
    def validate_retry_backoff_range(self) -> Self:
        if self.retry_backoff_max_seconds < self.retry_backoff_base_seconds:
            raise ValueError("retry_backoff_max_seconds must be greater than or equal to retry_backoff_base_seconds")
        return self

    @model_validator(mode="after")
    def validate_symbol_providers(self) -> Self:
        overrides = self._parse_symbol_providers()
        unknown = set(overrides) - set(self.symbol_list)
        if unknown:
            raise ValueError(f"symbol_providers mentions symbols not in symbols: {sorted(unknown)}")
        return self

    @model_validator(mode="after")
    def validate_batch_size_fits_rate_limit(self) -> Self:
        if self.twelvedata_batch_size > self.twelvedata_per_minute_limit:
            raise ValueError("twelvedata_batch_size must not exceed twelvedata_per_minute_limit")
        return self
    
    @model_validator(mode="after")
    def validate_every_symbol_has_exchange(self) -> Self:
        parsed = self._parse_symbol_exchanges()
        missing = [symbol for symbol in self.symbol_list if symbol not in parsed]
        if missing:
            raise ValueError(f"symbol_exchanges is missing an exchange for: {missing}")
        return self
    
    @model_validator(mode="after")
    def validate_every_exchange_has_schedule(self) -> Self:
        schedules = self._parse_exchange_schedules()
        used = set(self.exchange_map.values())
        missing = sorted(used - set(schedules))
        if missing:
            raise ValueError(f"exchange_schedules is missing a schedule for: {missing}")
        return self  
    
    @model_validator(mode="after")
    def validate_every_exchange_has_trading_days(self) -> Self:
        trading_days = self._parse_trading_days()
        used = set(self.exchange_map.values())
        missing = sorted(used - set(trading_days))
        if missing:
            raise ValueError(f"exchange_trading_days is missing trading days for: {missing}")
        return self
    
    @model_validator(mode="after")
    def validate_metric_window_order(self) -> Self:
        if self.metric_window_short >= self.metric_window_long:
            raise ValueError("metric_window_short must be smaller than metric_window_long")
        return self    
    
    @model_validator(mode="after")
    def validate_quality_threshold_order(self) -> Self:
        if self.quality_invalid_rate_warn > self.quality_invalid_rate_fail:
            raise ValueError("quality_invalid_rate_warn must not exceed quality_invalid_rate_fail")
        if self.quality_missing_days_warn > self.quality_missing_days_fail:
            raise ValueError("quality_missing_days_warn must not exceed quality_missing_days_fail")
        return self
    
    @model_validator(mode="after")
    def validate_pool_names_are_different(self) -> Self:
        if self.twelvedata_pool_name == self.eodhd_pool_name:
            raise ValueError("twelvedata_pool_name and eodhd_pool_name must be different")
        return self
    
    @model_validator(mode="after")
    def validate_providers_are_configured(self) -> Self:
        if not self.providers:
            return self  # old-style setup during the migration
        used = set(self.provider_map.values())
        missing = sorted(used - set(self.providers))
        if missing:
            raise ValueError(f"providers is missing configuration for: {missing}")
        return self