"""
Central configuration module.
All environment variables are loaded here.
No business logic module should call os.getenv() directly.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import field_validator
from pydantic_settings import BaseSettings

# Resolve .env relative to this file's location (backend/)
_ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH, override=False)


class Settings(BaseSettings):
    # ── Secrets ────────────────────────────────────────────────────────────────
    groq_api_key: Optional[str] = None
    tavily_api_key: Optional[str] = None

    # ── Models / LLM ──────────────────────────────────────────────────────────
    groq_model: str = "openai/gpt-oss-20b"

    # ── Database ───────────────────────────────────────────────────────────────
    database_url: str = "sqlite:///./data/app.db"

    # ── Knowledge base ─────────────────────────────────────────────────────────
    knowledge_base_path: str = "./data/knowledge_base"

    # ── CORS ───────────────────────────────────────────────────────────────────
    frontend_origin: str = "http://localhost:3000"

    # ── Server ─────────────────────────────────────────────────────────────────
    # Default to 0.0.0.0 so the server accepts external traffic in production.
    # On localhost this is still safe — the OS firewall controls exposure.
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    # Railway injects $PORT automatically. This field reads it so that
    # the startup command can use settings.effective_port if needed.
    port: int = 8000  # Populated from $PORT env var on Railway

    # ── Research limits ────────────────────────────────────────────────────────
    max_queries_per_run: int = 18
    max_search_results_per_query: int = 5
    max_sources_per_run: int = 40
    page_fetch_timeout_seconds: int = 15
    page_fetch_retries: int = 2

    # ── RAG ────────────────────────────────────────────────────────────────────
    rag_top_k: int = 6
    rag_similarity_threshold: float = 0.30
    embedding_model: str = "all-MiniLM-L6-v2"
    chunk_size: int = 512
    chunk_overlap: int = 64

    # ── Strategy ───────────────────────────────────────────────────────────────
    min_evidence_for_recommendation: int = 2

    class Config:
        env_file = str(_ENV_PATH)
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"

    # ── Feature flags ──────────────────────────────────────────────────────────
    @property
    def groq_available(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def tavily_available(self) -> bool:
        return bool(self.tavily_api_key)

    @property
    def knowledge_base_available(self) -> bool:
        kb = Path(self.knowledge_base_path)
        return (kb / "faiss.index").exists() and (kb / "chunks.json").exists()

    def require_groq(self) -> str:
        if not self.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Add it to backend/.env to enable LLM explanations."
            )
        return self.groq_api_key

    def require_tavily(self) -> str:
        if not self.tavily_api_key:
            raise RuntimeError(
                "TAVILY_API_KEY is not set. Add it to backend/.env to enable web research."
            )
        return self.tavily_api_key


# Singleton – import `settings` everywhere
settings = Settings()
