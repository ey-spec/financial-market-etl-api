from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ensure the repository root (containing the existing `etl` package) is importable
_REPO_ROOT = Path(__file__).resolve().parents[3]
if (_REPO_ROOT / "etl").exists() and str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

try:
    from etl.db import AnalyticsReaderSettings as _EtlAnalyticsReaderSettings
except ImportError:  # pragma: no cover - fallback when backend is packaged standalone
    _EtlAnalyticsReaderSettings = None  # type: ignore[misc, assignment]


class DashboardDatabaseSettings(BaseSettings):
    """Read-only database settings targeting the existing `analytics_reader` role."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, gt=0, le=65535)
    postgres_db: str
    analytics_reader_password: SecretStr

    @field_validator("postgres_host", "postgres_db")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned

    @field_validator("analytics_reader_password")
    @classmethod
    def validate_password_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("analytics_reader_password must not be empty")
        return value

    @property
    def connection_kwargs(self) -> dict[str, Any]:
        return {
            "host": self.postgres_host,
            "port": self.postgres_port,
            "dbname": self.postgres_db,
            "user": "analytics_reader",
            "password": self.analytics_reader_password.get_secret_value(),
        }


def load_analytics_reader_settings() -> Any:
    """Reuse etl.db.AnalyticsReaderSettings when available so DB config has a single source of truth."""
    if _EtlAnalyticsReaderSettings is not None:
        return _EtlAnalyticsReaderSettings()  # type: ignore[call-arg]
    return DashboardDatabaseSettings()  # type: ignore[call-arg]


class BackendSettings(BaseSettings):
    """Application configuration for the Financial Market Analytics Dashboard API."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    api_title: str = "Financial Market Analytics Dashboard API"
    api_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    db_pool_min_size: int = Field(default=1, ge=1, le=20)
    db_pool_max_size: int = Field(default=10, ge=1, le=50)
    db_statement_timeout_ms: int = Field(default=15000, ge=1000, le=120000)

    default_page_limit: int = Field(default=100, ge=1, le=1000)
    max_page_limit: int = Field(default=1000, ge=10, le=5000)
    default_price_range_days: int = Field(default=90, ge=1, le=3660)
    max_price_range_days: int = Field(default=1825, ge=1, le=7300)
    max_export_rows: int = Field(default=10000, ge=100, le=100000)

    metric_window_short: int = Field(default=7, gt=0)
    metric_window_long: int = Field(default=30, gt=0)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
