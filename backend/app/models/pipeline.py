from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class PipelineRunRecord:
    run_id: UUID
    airflow_dag_id: str | None
    airflow_run_id: str | None
    trigger_type: str
    mode: str
    status: str
    quality_status: str | None
    params: dict[str, Any]
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime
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
    error_type: str | None
    error_message: str | None


@dataclass(frozen=True)
class PipelineRunSymbolRecord:
    run_id: UUID
    symbol: str
    provider: str
    batch_no: int | None
    status: str
    rows_extracted: int
    rows_rejected: int
    duplicates_removed: int
    rows_inserted: int
    rows_updated: int
    rows_unchanged: int
    rows_loaded: int
    rows_recalculated: int
    error_type: str | None
    error_message: str | None
    started_at: datetime | None
    ended_at: datetime | None
    updated_at: datetime
