from __future__ import annotations

from collections.abc import Generator
from typing import Any

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

from app.core.config import BackendSettings, load_analytics_reader_settings
from app.core.exceptions import DatabaseUnavailableError


def _configure_readonly_connection(statement_timeout_ms: int):
    def _configure(conn: psycopg.Connection[Any]) -> None:
        conn.autocommit = True
        conn.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        conn.execute(f"SET statement_timeout = {int(statement_timeout_ms)}")

    return _configure


class DatabaseManager:
    """Manages a read-only PostgreSQL connection pool using the `analytics_reader` role."""

    def __init__(self, settings: BackendSettings, reader_settings: Any | None = None) -> None:
        self._settings = settings
        self._reader_settings = reader_settings
        self._pool: ConnectionPool[psycopg.Connection[Any]] | None = None

    def open(self) -> None:
        if self._pool is not None:
            return
        reader_cfg = self._reader_settings or load_analytics_reader_settings()
        conninfo = make_conninfo(**reader_cfg.connection_kwargs)
        self._pool = ConnectionPool(
            conninfo=conninfo,
            min_size=self._settings.db_pool_min_size,
            max_size=self._settings.db_pool_max_size,
            open=True,
            configure=_configure_readonly_connection(self._settings.db_statement_timeout_ms),
            kwargs={"autocommit": True},
        )

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None

    def get_connection(self) -> Generator[psycopg.Connection[Any], None, None]:
        if self._pool is None:
            try:
                self.open()
            except Exception as exc:
                raise DatabaseUnavailableError("PostgreSQL connection pool is unavailable") from exc
        assert self._pool is not None
        try:
            with self._pool.connection(timeout=5.0) as conn:
                yield conn
        except psycopg.Error as exc:
            raise DatabaseUnavailableError("Failed to acquire or execute on PostgreSQL connection") from exc
        except TimeoutError as exc:
            raise DatabaseUnavailableError("Timed out waiting for a PostgreSQL connection") from exc

    def check_health(self) -> bool:
        try:
            if self._pool is None:
                self.open()
            assert self._pool is not None
            with self._pool.connection(timeout=3.0) as conn:
                row = conn.execute("SELECT 1").fetchone()
                return row is not None and row[0] == 1
        except Exception:
            return False
