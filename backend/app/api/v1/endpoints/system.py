from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.dependencies import get_system_health_service
from app.schemas.system import HealthResponse, ReadyResponse, SystemStatusResponse
from app.services.system_health_service import SystemHealthService

health_router = APIRouter(tags=["System Health"])
system_router = APIRouter(prefix="/system", tags=["System Health"])


@health_router.get("/health", response_model=HealthResponse, summary="API liveness check")
def get_health(
    service: SystemHealthService = Depends(get_system_health_service),
) -> HealthResponse:
    return service.get_liveness()


@health_router.get("/ready", response_model=ReadyResponse, summary="Database readiness check")
def get_ready(
    service: SystemHealthService = Depends(get_system_health_service),
) -> ReadyResponse:
    return service.get_readiness()


@system_router.get("/status", response_model=SystemStatusResponse, summary="Comprehensive system status and telemetry")
def get_system_status(
    service: SystemHealthService = Depends(get_system_health_service),
) -> SystemStatusResponse:
    return service.get_system_status()
