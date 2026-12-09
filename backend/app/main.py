from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.endpoints.system import health_router
from app.api.v1.router import api_v1_router
from app.core.config import BackendSettings
from app.core.database import DatabaseManager
from app.core.exceptions import register_exception_handlers


def create_app(settings: BackendSettings | None = None, db_manager: DatabaseManager | None = None) -> FastAPI:
    app_settings = settings or BackendSettings()
    manager = db_manager or DatabaseManager(app_settings)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        app_instance.state.settings = app_settings
        app_instance.state.db_manager = manager
        try:
            manager.open()
        except Exception:
            # Allow API to start so /health works and /ready returns 503 until PostgreSQL becomes reachable
            pass
        try:
            yield
        finally:
            manager.close()

    app = FastAPI(
        title=app_settings.api_title,
        version=app_settings.api_version,
        description=(
            "Read-only REST API for the Financial Market Analytics Dashboard. "
            "Connects to PostgreSQL via the least-privilege `analytics_reader` role. "
            "Returns are expressed as decimal fractions (0.0125 = +1.25%). "
            "Trading volumes are only comparable within a single symbol across time."
        ),
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.db_manager = manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_v1_router, prefix=app_settings.api_v1_prefix)
    return app


app = create_app()
