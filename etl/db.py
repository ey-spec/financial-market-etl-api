from typing import Any

import psycopg
from psycopg.conninfo import make_conninfo
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class EtlWriterSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, gt=0, le=65535)
    postgres_db: str
    etl_writer_password: SecretStr

    @field_validator("postgres_host", "postgres_db")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned

    @field_validator("etl_writer_password")
    @classmethod
    def validate_password_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("etl_writer_password must not be empty")
        return value

    @property
    def connection_kwargs(self) -> dict[str, Any]:
        return {
            "host": self.postgres_host,
            "port": self.postgres_port,
            "dbname": self.postgres_db,
            "user": "etl_writer",
            "password": self.etl_writer_password.get_secret_value(),
        }


class AnalyticsReaderSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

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


def connect_etl_writer(settings: EtlWriterSettings | None = None) -> psycopg.Connection[Any]:
    cfg = settings or EtlWriterSettings()  # type: ignore[call-arg]
    return psycopg.connect(make_conninfo(**cfg.connection_kwargs), autocommit=True)


def connect_analytics_reader(settings: AnalyticsReaderSettings | None = None) -> psycopg.Connection[Any]:
    cfg = settings or AnalyticsReaderSettings()  # type: ignore[call-arg]
    return psycopg.connect(make_conninfo(**cfg.connection_kwargs), autocommit=True)