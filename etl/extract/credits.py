from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import psycopg

RESERVE_CREDIT_SQL = """
INSERT INTO ops.api_usage (provider, usage_date, credits_used)
VALUES (%s, %s, 1)
ON CONFLICT (provider, usage_date)
DO UPDATE SET credits_used = ops.api_usage.credits_used + 1,
              updated_at = now()
WHERE ops.api_usage.credits_used < %s
RETURNING credits_used
"""


def _utc_now() -> datetime:
    return datetime.now(UTC)


def reserve_credit(
    conn: psycopg.Connection[Any],
    provider: str,
    daily_limit: int,
    now: Callable[[], datetime] = _utc_now,
) -> bool:
    """Reserve one credit from today's UTC budget for a provider."""
    if getattr(conn, "autocommit", True) is False:
        raise ValueError("Connection must have autocommit=True so credit reservations commit immediately")
    if daily_limit <= 0:
        return False
    current = now()
    usage_date = (current.astimezone(UTC) if current.tzinfo else current).date()
    with conn.transaction():
        row = conn.execute(RESERVE_CREDIT_SQL, (provider, usage_date, daily_limit)).fetchone()
    return row is not None