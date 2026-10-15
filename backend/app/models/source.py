"""SQLAlchemy ORM model for discovered Sources."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import String, Text, DateTime, ForeignKey, Float, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("runs.id"), nullable=False)

    url: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Classification
    source_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # official_website | review_platform | marketplace_directory | community_forum
    # news | blog_editorial | social_platform | other
    classification_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Discovery
    search_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    query_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    discovered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Fetch status
    fetch_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # fetched | snippet_only | unavailable | skipped
    fetched_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    fetch_timestamp: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Ranking
    relevance_score: Mapped[float] = mapped_column(Float, default=0.0)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    final_score: Mapped[float] = mapped_column(Float, default=0.0)
    score_breakdown: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return f"<Source id={self.id!r} domain={self.domain!r} category={self.source_category!r}>"
