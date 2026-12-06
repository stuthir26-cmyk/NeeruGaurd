"""FastAPI application entry point mounting Member 2 routers (Member 3 adds persistence routes)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routes.rainfall import router as rainfall_router
from app.routes.simulate import router as simulate_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title="NeeruGuard API",
        version="0.1.0",
        description="Rainwater planning, maintenance accountability, and evidence-labelled use records.",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(rainfall_router)
    application.include_router(simulate_router)

    @application.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok", "storage": "pending_member_3"}

    return application


app = create_app()
