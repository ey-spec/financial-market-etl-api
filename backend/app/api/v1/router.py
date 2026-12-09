from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    data_quality,
    market_data,
    overview,
    pipeline_runs,
    symbols,
    system,
)

api_v1_router = APIRouter()
api_v1_router.include_router(overview.router)
api_v1_router.include_router(symbols.router)
api_v1_router.include_router(market_data.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(pipeline_runs.router)
api_v1_router.include_router(data_quality.router)
api_v1_router.include_router(system.system_router)
