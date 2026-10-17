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
    # ── CORS ───────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            settings.frontend_origin,
            "https://aimarketinghelper-frontend.vercel.app",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_origin_regex=r"https://.*\.vercel\.app",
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
        if not settings.groq_available:
            logger.warning("GROQ_API_KEY not set. LLM explanations will use deterministic fallback.")
        if not settings.tavily_available:
            logger.warning("TAVILY_API_KEY not set. Web research will be skipped.")
        if not settings.knowledge_base_available:
            logger.info("Knowledge base not ingested yet. Use POST /api/v1/knowledge-base/ingest.")

    return app


app = create_app()
