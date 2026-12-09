from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class QualityCheckItem(BaseModel):
    result_id: int
    run_id: UUID
    check_name: str
    symbol: str | None = None
    status: str
    measured_value: float | None = None
    warn_threshold: float | None = None
    fail_threshold: float | None = None
    message: str | None = None
    checked_at: datetime


class RunQualityResponse(BaseModel):
    run_id: UUID
    quality_status: str
    pass_count: int = Field(ge=0)
    warn_count: int = Field(ge=0)
    fail_count: int = Field(ge=0)
    total_checks: int = Field(ge=0)
    checks: list[QualityCheckItem]
    note: str | None = None


class QualityRunHistoryItem(BaseModel):
    run_id: UUID
    mode: str
    trigger_type: str
    run_status: str
    quality_status: str
    started_at: datetime | None = None
    ended_at: datetime | None = None
    pass_count: int
    warn_count: int
    fail_count: int
    total_checks: int


class QualityCheckBreakdownItem(BaseModel):
    check_name: str
    pass_count: int
    warn_count: int
    fail_count: int
    total: int


class QualitySummaryResponse(BaseModel):
    overall_quality_status: str
    latest_run_id: UUID | None = None
    latest_run_ended_at: datetime | None = None
    pass_count: int = Field(ge=0)
    warn_count: int = Field(ge=0)
    fail_count: int = Field(ge=0)
    available_checks: list[str] = Field(default_factory=list)
    latest_checks: list[QualityCheckItem] = Field(default_factory=list)
    check_breakdown: list[QualityCheckBreakdownItem] = Field(default_factory=list)
    history: list[QualityRunHistoryItem] = Field(default_factory=list)


class QualityChecksListResponse(BaseModel):
    items: list[QualityCheckItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    available_checks: list[str] = Field(default_factory=list)
