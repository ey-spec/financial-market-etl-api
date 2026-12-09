from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID


@dataclass(frozen=True)
class QualityCheckRecord:
    result_id: int
    run_id: UUID
    check_name: str
    symbol: str | None
    status: str
    measured_value: float | None
    warn_threshold: float | None
    fail_threshold: float | None
    message: str | None
    checked_at: datetime


@dataclass(frozen=True)
class QualityRunSummaryRecord:
    run_id: UUID
    mode: str
    trigger_type: str
    run_status: str
    quality_status: str | None
    started_at: datetime | None
    ended_at: datetime | None
    pass_count: int
    warn_count: int
    fail_count: int
    total_checks: int


@dataclass(frozen=True)
class ApiUsageRecord:
    provider: str
    usage_date: date
    credits_used: int
    updated_at: datetime


@dataclass(frozen=True)
class SymbolWatermarkRecord:
    symbol: str
    exchange: str
    primary_provider: str
    last_loaded_date: date
    run_id: UUID | None
    updated_at: datetime
