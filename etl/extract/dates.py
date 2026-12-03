from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from etl.config import ExchangeSchedule

MAX_CHUNK_CALENDAR_DAYS = 5000


@dataclass(frozen=True)
class DateChunk:
    start_date: date
    end_date: date


def exchange_today(schedule: ExchangeSchedule, now_utc: datetime | None = None) -> date:
    current = now_utc or datetime.now(UTC)
    aware = current if current.tzinfo is not None else current.replace(tzinfo=UTC)
    return aware.astimezone(schedule.timezone).date()


def validate_ingestion_params(
    symbols: Sequence[str],
    configured_symbols: Collection[str],
    start_date: date | None,
    end_date: date | None,
    today: date,
) -> tuple[date, date] | None:
    """Validate CLI/DAG/API ingestion parameters.

    Returns (start_date, end_date) when explicit dates are supplied, or None for watermark mode.
    """
    if not symbols:
        raise ValueError("At least one symbol must be requested")

    configured = set(configured_symbols)
    unknown = [symbol for symbol in symbols if symbol not in configured]
    if unknown:
        raise ValueError(f"Requested symbols are not configured: {', '.join(unknown)}")

    if (start_date is None) != (end_date is None):
        raise ValueError("start_date and end_date must both be provided or both omitted")

    if start_date is not None and end_date is not None:
        if start_date > end_date:
            raise ValueError(f"start_date ({start_date.isoformat()}) must not be after end_date ({end_date.isoformat()})")
        if end_date > today:
            raise ValueError(f"end_date ({end_date.isoformat()}) must not be in the future (today is {today.isoformat()})")
        return (start_date, end_date)

    return None


def resolve_fetch_range(
    *,
    watermark: date | None,
    configured_start_date: date,
    today: date,
    explicit_range: tuple[date, date] | None = None,
) -> DateChunk | None:
    """Resolve the inclusive date range to fetch, or None when start > end (no_new_data)."""
    if explicit_range is not None:
        start, end = explicit_range
    else:
        start = watermark + timedelta(days=1) if watermark is not None else configured_start_date
        end = today

    if start > end:
        return None
    return DateChunk(start_date=start, end_date=end)


def split_date_chunks(
    start_date: date,
    end_date: date,
    max_days: int = MAX_CHUNK_CALENDAR_DAYS,
) -> list[DateChunk]:
    """Split [start_date, end_date] into inclusive chunks of at most max_days calendar days."""
    if max_days <= 0:
        raise ValueError("max_days must be positive")
    if start_date > end_date:
        return []

    chunks: list[DateChunk] = []
    cursor = start_date
    step = timedelta(days=max_days - 1)
    while cursor <= end_date:
        chunk_end = min(cursor + step, end_date)
        chunks.append(DateChunk(start_date=cursor, end_date=chunk_end))
        cursor = chunk_end + timedelta(days=1)
    return chunks


def has_preliminary_bar(
    bar_dates: Iterable[date],
    schedule: ExchangeSchedule,
    trading_days: Collection[int],
    now_utc: datetime | None = None,
) -> bool:
    """Return True if the response includes today's exchange date while the exchange is still open."""
    current = now_utc or datetime.now(UTC)
    aware = current if current.tzinfo is not None else current.replace(tzinfo=UTC)
    local_now = aware.astimezone(schedule.timezone)
    local_today = local_now.date()

    if local_today not in set(bar_dates):
        return False
    if local_now.weekday() not in set(trading_days):
        return False
    return local_now.time() < schedule.close_time