from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

import psycopg

from app.core.exceptions import NotFoundError, ValidationError
from app.repositories.data_quality_repository import DataQualityRepository
from app.repositories.pipeline_runs_repository import PipelineRunsRepository
from app.schemas.pipeline import (
    PipelineRunDetailResponse,
    PipelineRunListResponse,
    PipelineRunSymbolsResponse,
)
from app.services._mappers import to_pipeline_run_item, to_pipeline_run_symbol_item

_VALID_RUN_STATUSES = frozenset({"queued", "running", "success", "failed"})
_VALID_MODES = frozenset({"incremental", "backfill", "reprocess"})
_VALID_TRIGGERS = frozenset({"scheduled", "manual", "api"})
_VALID_SYMBOL_STATUSES = frozenset({"pending", "success", "no_new_data", "failed", "quarantined", "deferred"})


class PipelineMonitoringService:
    """Read-only business logic for monitoring ETL pipeline runs and symbol execution details."""

    def __init__(
        self,
        *,
        conn: psycopg.Connection[Any],
        runs_repo: PipelineRunsRepository,
        quality_repo: DataQualityRepository,
    ) -> None:
        self._conn = conn
        self._runs_repo = runs_repo
        self._quality_repo = quality_repo

    def list_runs(
        self,
        *,
        status: str | None = None,
        mode: str | None = None,
        trigger_type: str | None = None,
        started_from: date | None = None,
        started_to: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> PipelineRunListResponse:
        if status and status.lower() not in _VALID_RUN_STATUSES:
            raise ValidationError(f"Invalid status '{status}'", details=[{"allowed": sorted(_VALID_RUN_STATUSES)}])
        if mode and mode.lower() not in _VALID_MODES:
            raise ValidationError(f"Invalid mode '{mode}'", details=[{"allowed": sorted(_VALID_MODES)}])
        if trigger_type and trigger_type.lower() not in _VALID_TRIGGERS:
            raise ValidationError(
                f"Invalid trigger_type '{trigger_type}'",
                details=[{"allowed": sorted(_VALID_TRIGGERS)}],
            )
        if started_from is not None and started_to is not None and started_from > started_to:
            raise ValidationError("started_from must not be after started_to")

        rows, total = self._runs_repo.list_runs(
            self._conn,
            status=status,
            mode=mode,
            trigger_type=trigger_type,
            started_from=started_from,
            started_to=started_to,
            limit=limit,
            offset=offset,
        )
        return PipelineRunListResponse(
            items=[to_pipeline_run_item(r) for r in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_run_detail(self, run_id: UUID) -> PipelineRunDetailResponse:
        run_rec = self._runs_repo.get_run(self._conn, run_id)
        if run_rec is None:
            raise NotFoundError(f"Pipeline run '{run_id}' was not found", code="run_not_found")
        symbols = self._runs_repo.get_run_symbols(self._conn, run_id)
        run_item = to_pipeline_run_item(run_rec)
        note: str | None = None
        if run_rec.status == "queued":
            note = "Run is queued; per-symbol rows are created when execution begins."
        elif run_rec.status == "running":
            note = "Run is in progress; ended_at and aggregate totals are finalized upon completion."
        return PipelineRunDetailResponse(
            run=run_item,
            symbols=[to_pipeline_run_symbol_item(s) for s in symbols],
            note=note,
        )

    def get_run_symbols(self, run_id: UUID, *, status: str | None = None) -> PipelineRunSymbolsResponse:
        if status and status.lower() not in _VALID_SYMBOL_STATUSES:
            raise ValidationError(
                f"Invalid symbol status '{status}'",
                details=[{"allowed": sorted(_VALID_SYMBOL_STATUSES)}],
            )
        run_rec = self._runs_repo.get_run(self._conn, run_id)
        if run_rec is None:
            raise NotFoundError(f"Pipeline run '{run_id}' was not found", code="run_not_found")
        symbols = self._runs_repo.get_run_symbols(self._conn, run_id, status=status)
        return PipelineRunSymbolsResponse(
            run_id=run_id,
            run_status=run_rec.status,
            items=[to_pipeline_run_symbol_item(s) for s in symbols],
        )
