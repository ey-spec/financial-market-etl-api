from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


class QualityStatus(StrEnum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class CheckResult:
    check_name: str
    status: QualityStatus
    measured_value: float
    warn_threshold: float
    fail_threshold: float
    message: str
    symbol_id: int | None = None


def evaluate_status(value: float, warn: float, fail: float) -> QualityStatus:
    """fail at or above the fail threshold (but never for a clean 0), warn above the warn threshold."""
    if value > 0 and value >= fail:
        return QualityStatus.FAIL
    if value > warn:
        return QualityStatus.WARN
    return QualityStatus.PASS


def overall_status(results: Iterable[CheckResult]) -> QualityStatus:
    statuses = {r.status for r in results}
    if QualityStatus.FAIL in statuses:
        return QualityStatus.FAIL
    if QualityStatus.WARN in statuses:
        return QualityStatus.WARN
    return QualityStatus.PASS


def count_check(name: str, symbol_id: int | None, count: int, message: str) -> CheckResult:
    """Hard rule: any occurrence fails (warn=0, fail=1)."""
    return CheckResult(name, evaluate_status(count, 0, 1), count, 0, 1, message, symbol_id)


def missing_trading_days(actual_dates: Collection[date], trading_days: Collection[int]) -> tuple[int, int]:
    """Return (expected, missing) trading days between the first and last actual date.

    trading_days uses Python weekday numbers (MON=0 ... SUN=6), same as settings.trading_days_map.
    """
    if not actual_dates:
        return (0, 0)
    start, end = min(actual_dates), max(actual_dates)
    days = (end - start).days + 1
    expected = {start + timedelta(days=i) for i in range(days) if (start + timedelta(days=i)).weekday() in trading_days}
    return (len(expected), len(expected - set(actual_dates)))