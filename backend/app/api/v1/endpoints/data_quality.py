from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_data_quality_service
from app.schemas.quality import QualityChecksListResponse, QualitySummaryResponse
from app.services.data_quality_service import DataQualityService

router = APIRouter(prefix="/quality", tags=["Data Quality"])


@router.get(
    "/summary",
    response_model=QualitySummaryResponse,
    summary="Get overall data quality summary and run history",
)
def get_quality_summary(
    history_limit: int = Query(default=25, ge=1, le=100),
    service: DataQualityService = Depends(get_data_quality_service),
) -> QualitySummaryResponse:
    return service.get_quality_summary(history_limit=history_limit)


@router.get(
    "/checks",
    response_model=QualityChecksListResponse,
    summary="List data quality check results across runs and symbols",
)
def list_quality_checks(
    run_id: UUID | None = Query(default=None),
    symbol: str | None = Query(default=None),
    status: str | None = Query(default=None),
    check_name: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    service: DataQualityService = Depends(get_data_quality_service),
) -> QualityChecksListResponse:
    return service.list_quality_checks(
        run_id=run_id,
        symbol=symbol,
        status=status,
        check_name=check_name,
        limit=limit,
        offset=offset,
    )
