from typing import Any

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, gt=0, le=65535)
    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr

    @field_validator("postgres_host", "postgres_db", "postgres_user")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        cleaned_value = value.strip()
        if not cleaned_value:
            raise ValueError("must not be empty")
        return cleaned_value

    @field_validator("postgres_password")
    @classmethod
    def validate_password_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("postgres_password must not be empty")
        return value

    @property
    def connection_kwargs(self) -> dict[str, Any]:
        return {
            "host": self.postgres_host,
            "port": self.postgres_port,
            "dbname": self.postgres_db,
            "user": self.postgres_user,
            "password": self.postgres_password.get_secret_value(),
        }
        
class RolePasswordSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    analytics_reader_password: SecretStr
    etl_writer_password: SecretStr

    @field_validator("analytics_reader_password", "etl_writer_password")
    @classmethod
    def validate_password_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("password must not be empty")
        return value

    @property
    def by_role(self) -> dict[str, SecretStr]:
        return {
            "analytics_reader": self.analytics_reader_password,
            "etl_writer": self.etl_writer_password,
        }