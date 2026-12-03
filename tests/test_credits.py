from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, datetime
from typing import Any, cast

import psycopg

from etl.extract.credits import RESERVE_CREDIT_SQL, reserve_credit


class FakeCursor:
    def __init__(self, row: tuple[int, ...] | None) -> None:
        self._row = row

    def fetchone(self) -> tuple[int, ...] | None:
        return self._row


class FakeConnection:
    def __init__(self, row: tuple[int, ...] | None) -> None:
        self._row = row
        self.transactions = 0
        self.executed: list[tuple[str, tuple[Any, ...]]] = []

    def transaction(self) -> AbstractContextManager[None]:
        self.transactions += 1
        return nullcontext()

    def execute(self, sql: str, params: tuple[Any, ...]) -> FakeCursor:
        self.executed.append((sql, params))
        return FakeCursor(self._row)


def test_reserve_credit_returns_true_when_budget_available() -> None:
    conn = FakeConnection(row=(1,))
    before = datetime.now(UTC).date()

    result = reserve_credit(cast(psycopg.Connection[Any], conn), "twelvedata", 800)

    after = datetime.now(UTC).date()
    assert result is True
    assert conn.transactions == 1
    assert len(conn.executed) == 1
    sql, params = conn.executed[0]
    assert sql == RESERVE_CREDIT_SQL
    assert params[0] == "twelvedata"
    assert before <= params[1] <= after
    assert params[2] == 800


def test_reserve_credit_returns_false_when_budget_exhausted() -> None:
    conn = FakeConnection(row=None)

    result = reserve_credit(cast(psycopg.Connection[Any], conn), "eodhd", 20)

    assert result is False
    assert conn.transactions == 1
    assert len(conn.executed) == 1


def test_reserve_credit_skips_db_when_daily_limit_is_zero() -> None:
    conn = FakeConnection(row=(1,))

    result = reserve_credit(cast(psycopg.Connection[Any], conn), "twelvedata", 0)

    assert result is False
    assert conn.transactions == 0
    assert conn.executed == []


def test_reserve_credit_skips_db_when_daily_limit_is_negative() -> None:
    conn = FakeConnection(row=(1,))

    result = reserve_credit(cast(psycopg.Connection[Any], conn), "twelvedata", -5)

    assert result is False
    assert conn.transactions == 0
    assert conn.executed == []