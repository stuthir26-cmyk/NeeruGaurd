"""FastAPI application entry point mounting Member 2 and Member 3 routers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import Base, get_engine
from app.routes.alerts import router as alerts_router
from app.routes.buildings import router as buildings_router
from app.routes.export import router as export_router
from app.routes.photos import router as photos_router
from app.routes.plans import router as plans_router
from app.routes.quotes import router as quotes_router
from app.routes.rainfall import router as rainfall_router
from app.routes.records import router as records_router
from app.routes.simulate import router as simulate_router
from app.routes.site import router as site_router
from app.routes.tasks import router as tasks_router


@asynccontextmanager
async def lifespan(_application: FastAPI) -> AsyncIterator[None]:
    """Add tables that a local SQLite file made by an older version does not have yet."""
    if get_settings().database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=get_engine())
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title="NeeruGuard API",
        version="0.2.0",
        description="Rainwater planning, maintenance accountability, and evidence-labelled use records.",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        formatted = []
        for err in exc.errors():
            loc = [str(part) for part in err.get("loc", ()) if part != "body"]
            field_name = ".".join(loc) if loc else "request"
            formatted.append({"field": field_name, "message": err.get("msg", "Invalid value")})
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": formatted},
        )

    application.include_router(rainfall_router)
    application.include_router(simulate_router)
    application.include_router(buildings_router)
    application.include_router(quotes_router)
    application.include_router(plans_router)
    application.include_router(tasks_router)
    application.include_router(alerts_router)
    application.include_router(photos_router)
    application.include_router(records_router)
    application.include_router(export_router)
    application.include_router(site_router)

    @application.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        current = get_settings()
        storage_mode = "sqlite" if current.database_url.startswith("sqlite") else "postgresql"
        return {"status": "ok", "storage": storage_mode}

    return application


app = create_app()
