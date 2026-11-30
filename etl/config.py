from datetime import date
from typing import Self
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    twelvedata_api_key: SecretStr
    twelvedata_base_url: str = "https://api.twelvedata.com"
    symbols: str
    start_date: date
    
    request_timeout_seconds: int = Field(default=30 , gt=0) 
    max_retries: int = Field(default=5, ge=0)
    
    retry_backoff_base_seconds : float = Field(default=2.0, gt=0)
    retry_backoff_max_seconds: float = Field(default=60.0, gt=0)
    
    twelvedata_per_minute_limit: int = Field(default=8, gt=0)
    twelvedata_batch_pause_seconds: int = Field(default=60, gt=0)
    twelvedata_daily_credit_limit: int = Field(default=800, gt=0)

    @property
    def symbol_list(self) -> list[str]:
        return [s.strip() for s in self.symbols.split(",") if s.strip()]
    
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
    
    @model_validator(mode="after")
    def validate_retry_backoff_range(self) -> Self:
        if self.retry_backoff_max_seconds < self.retry_backoff_base_seconds:
            raise ValueError("retry_backoff_max_seconds must be greater than or equal to retry_backoff_base_seconds")
        return self

    
