from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import UUID

import psycopg

from app.core.exceptions import NotFoundError, ValidationError
from app.repositories.data_quality_repository import DataQualityRepository
from app.repositories.pipeline_runs_repository import PipelineRunsRepository
from app.schemas.quality import (
    QualityCheckBreakdownItem,
    QualityChecksListResponse,
    QualityRunHistoryItem,
    QualitySummaryResponse,
    RunQualityResponse,
)
from app.services._mappers import to_quality_check_item

_VALID_QUALITY_CHECK_STATUSES = frozenset({"pass", "warn", "fail"})


class DataQualityService:
    """Business logic for data-quality reports and historical quality audit summaries."""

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

    def get_run_quality(self, run_id: UUID) -> RunQualityResponse:
        run_rec = self._runs_repo.get_run(self._conn, run_id)
        if run_rec is None:
            raise NotFoundError(f"Pipeline run '{run_id}' was not found", code="run_not_found")

        quality_status = run_rec.quality_status or "unavailable"
        if quality_status in ("skipped", "unavailable"):
            return RunQualityResponse(
                run_id=run_id,
                quality_status=quality_status,
                pass_count=0,
                warn_count=0,
                fail_count=0,
                total_checks=0,
                checks=[],
                note=(
                    "Quality checks were skipped for this run (no data loaded)."
                    if quality_status == "skipped"
                    else "Quality check results are not yet available for this run."
                ),
            )

        checks = self._quality_repo.get_run_checks(self._conn, run_id)
        pass_count = sum(1 for c in checks if c.status == "pass")
        warn_count = sum(1 for c in checks if c.status == "warn")
        fail_count = sum(1 for c in checks if c.status == "fail")

        # Never report unavailable checks as passed
        note: str | None = None
        if not checks:
            quality_status = "unavailable"
            note = "No quality check rows were recorded for this run."

        return RunQualityResponse(
            run_id=run_id,
            quality_status=quality_status,
            pass_count=pass_count,
            warn_count=warn_count,
            fail_count=fail_count,
            total_checks=len(checks),
            checks=[to_quality_check_item(c) for c in checks],
            note=note,
        )

    def get_quality_summary(self, *, history_limit: int = 25) -> QualitySummaryResponse:
        history_rows = self._quality_repo.get_quality_history(self._conn, limit=history_limit)
        available_checks = self._quality_repo.list_distinct_check_names(self._conn)

        latest_run = self._runs_repo.get_latest_run(self._conn)
        latest_checks = []
        overall_status = "unavailable"
        pass_count = 0
        warn_count = 0
        fail_count = 0
        latest_run_id: UUID | None = None
        latest_run_ended_at = None

        # Prefer the most recent run that has a recorded quality status
        target_run = latest_run
        for item in history_rows:
            if item.quality_status in ("pass", "warn", "fail"):
                latest_run_id = item.run_id
                latest_run_ended_at = item.ended_at
                overall_status = item.quality_status
                break
        if latest_run_id is None and target_run is not None:
            latest_run_id = target_run.run_id
            latest_run_ended_at = target_run.ended_at
            overall_status = target_run.quality_status or "unavailable"

        if latest_run_id is not None:
            raw_checks = self._quality_repo.get_run_checks(self._conn, latest_run_id)
            latest_checks = [to_quality_check_item(c) for c in raw_checks]
            pass_count = sum(1 for c in raw_checks if c.status == "pass")
            warn_count = sum(1 for c in raw_checks if c.status == "warn")
            fail_count = sum(1 for c in raw_checks if c.status == "fail")
            if overall_status in ("pass", "warn", "fail") and not raw_checks:
                overall_status = "unavailable"

        breakdown_map: dict[str, dict[str, int]] = defaultdict(lambda: {"pass": 0, "warn": 0, "fail": 0})
        for chk in latest_checks:
            if chk.status in ("pass", "warn", "fail"):
                breakdown_map[chk.check_name][chk.status] += 1

        check_breakdown = [
            QualityCheckBreakdownItem(
                check_name=name,
                pass_count=counts["pass"],
                warn_count=counts["warn"],
                fail_count=counts["fail"],
                total=counts["pass"] + counts["warn"] + counts["fail"],
            )
            for name, counts in sorted(breakdown_map.items())
        ]

        history = [
            QualityRunHistoryItem(
                run_id=h.run_id,
                mode=h.mode,
                trigger_type=h.trigger_type,
                run_status=h.run_status,
                quality_status=h.quality_status or "unavailable",
                started_at=h.started_at,
                ended_at=h.ended_at,
                pass_count=h.pass_count,
                warn_count=h.warn_count,
                fail_count=h.fail_count,
                total_checks=h.total_checks,
            )
            for h in history_rows
        ]

        return QualitySummaryResponse(
            overall_quality_status=overall_status,
            latest_run_id=latest_run_id,
            latest_run_ended_at=latest_run_ended_at,
            pass_count=pass_count,
            warn_count=warn_count,
            fail_count=fail_count,
            available_checks=available_checks,
            latest_checks=latest_checks,
            check_breakdown=check_breakdown,
            history=history,
        )

    def list_quality_checks(
        self,
        *,
        run_id: UUID | None = None,
        symbol: str | None = None,
        status: str | None = None,
        check_name: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> QualityChecksListResponse:
        if status and status.lower() not in _VALID_QUALITY_CHECK_STATUSES:
            raise ValidationError(
                f"Invalid check status '{status}'",
                details=[{"allowed": sorted(_VALID_QUALITY_CHECK_STATUSES)}],
            )
        rows, total = self._quality_repo.list_checks(
            self._conn,
            run_id=run_id,
            symbol=symbol,
            status=status,
            check_name=check_name,
            limit=limit,
            offset=offset,
        )
        available_checks = self._quality_repo.list_distinct_check_names(self._conn)
        return QualityChecksListResponse(
            items=[to_quality_check_item(r) for r in rows],
            total=total,
            limit=limit,
            offset=offset,
            available_checks=available_checks,
        )
