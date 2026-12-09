from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_data_quality_service, get_pipeline_monitoring_service
from app.schemas.pipeline import (
    PipelineRunDetailResponse,
    PipelineRunListResponse,
    PipelineRunSymbolsResponse,
)
from app.schemas.quality import RunQualityResponse
from app.services.data_quality_service import DataQualityService
from app.services.pipeline_monitoring_service import PipelineMonitoringService

router = APIRouter(prefix="/runs", tags=["Pipeline Runs"])


@router.get("", response_model=PipelineRunListResponse, summary="List pipeline runs with filters and pagination")
def list_runs(
    status: str | None = Query(default=None),
    mode: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
    started_from: date | None = Query(default=None),
    started_to: date | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: PipelineMonitoringService = Depends(get_pipeline_monitoring_service),
) -> PipelineRunListResponse:
    return service.list_runs(
        status=status,
        mode=mode,
        trigger_type=trigger_type,
        started_from=started_from,
        started_to=started_to,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{run_id}",
    response_model=PipelineRunDetailResponse,
    summary="Get pipeline run detail and per-symbol breakdown",
)
def get_run_detail(
    run_id: UUID,
    service: PipelineMonitoringService = Depends(get_pipeline_monitoring_service),
) -> PipelineRunDetailResponse:
    return service.get_run_detail(run_id)


@router.get(
    "/{run_id}/symbols",
    response_model=PipelineRunSymbolsResponse,
    summary="Get per-symbol execution counters for a run",
)
def get_run_symbols(
    run_id: UUID,
    status: str | None = Query(default=None),
    service: PipelineMonitoringService = Depends(get_pipeline_monitoring_service),
) -> PipelineRunSymbolsResponse:
    return service.get_run_symbols(run_id, status=status)


@router.get("/{run_id}/quality", response_model=RunQualityResponse, summary="Get data quality check results for a run")
def get_run_quality(
    run_id: UUID,
    service: DataQualityService = Depends(get_data_quality_service),
) -> RunQualityResponse:
    return service.get_run_quality(run_id)
