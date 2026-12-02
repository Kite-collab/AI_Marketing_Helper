"""
FastAPI application entry point.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.core.logging_config import configure_logging
from app.api import api_router

configure_logging()
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Marketing Intelligence API",
        description=(
            "Evidence-driven AI marketing intelligence for small and medium-sized businesses. "
            "All recommendations are grounded in real evidence, not invented advice."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── CORS ───────────────────────────────────────────────────────────────────
    configured_origins = [
        origin.strip().rstrip("/")
        for origin in settings.frontend_origin.split(",")
        if origin.strip()
    ]
    allow_origins = list(dict.fromkeys([
        *configured_origins,
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_origin_regex=r"https://.*\.amplifyapp\.com",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routes ─────────────────────────────────────────────────────────────────
    app.include_router(api_router, prefix="/api/v1")

    # ── Health endpoint ────────────────────────────────────────────────────────
    @app.get("/health", tags=["health"])
    def health():
        return {
            "status": "ok",
            "groq_available": settings.groq_available,
            "tavily_available": settings.tavily_available,
            "knowledge_base_available": settings.knowledge_base_available,
            "model": settings.groq_model if settings.groq_available else None,
        }

    # ── Startup ────────────────────────────────────────────────────────────────
    @app.on_event("startup")
    def on_startup():
        logger.info("Initializing database...")
        init_db()
        logger.info("AI Marketing Intelligence API started.")

    return app



app = create_app()
