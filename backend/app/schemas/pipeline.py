from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class PipelineRunItem(BaseModel):
    run_id: UUID
    airflow_dag_id: str | None = None
    airflow_run_id: str | None = None
    trigger_type: str
    mode: str
    status: str
    quality_status: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    created_at: datetime
    duration_seconds: float | None = None
    is_in_progress: bool = False
    symbols_requested: int
    symbols_succeeded: int
    symbols_no_new_data: int
    symbols_failed: int
    symbols_quarantined: int
    symbols_deferred: int
    rows_extracted: int
    rows_rejected: int
    duplicates_removed: int
    rows_inserted: int
    rows_updated: int
    rows_unchanged: int
    rows_loaded: int
    rows_recalculated: int
    error_type: str | None = None
    error_message: str | None = None


class PipelineRunListResponse(BaseModel):
    items: list[PipelineRunItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class PipelineRunSymbolItem(BaseModel):
    run_id: UUID
    symbol: str
    provider: str
    batch_no: int | None = None
    status: str
    rows_extracted: int
    rows_rejected: int
    duplicates_removed: int
    rows_inserted: int
    rows_updated: int
    rows_unchanged: int
    rows_loaded: int
    rows_recalculated: int
    error_type: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    updated_at: datetime


class PipelineRunSymbolsResponse(BaseModel):
    run_id: UUID
    run_status: str
    items: list[PipelineRunSymbolItem]


class PipelineRunDetailResponse(BaseModel):
    run: PipelineRunItem
    symbols: list[PipelineRunSymbolItem]
    note: str | None = None
