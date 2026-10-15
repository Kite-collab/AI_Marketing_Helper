"""SQLAlchemy ORM model for Evidence items."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import String, Text, DateTime, ForeignKey, Float, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("runs.id"), nullable=False)
    source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("sources.id"), nullable=True)

    # Core claim
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    source_passage: Mapped[str | None] = mapped_column(Text, nullable=True)  # Original text

    # Categorization
    evidence_category: Mapped[str] = mapped_column(String(64), nullable=False)
    # customer_preference | customer_complaint | pricing | product_service
    # positioning | customer_experience | competitor_offering | market_trend

    # Provenance
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_direct: Mapped[bool] = mapped_column(default=True)
    extraction_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # rule_based | llm_extracted | snippet_only

    # Validation
    validation_status: Mapped[str] = mapped_column(String(32), default="uncertain")
    # valid | uncertain | invalid
    validation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Quality
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    is_duplicate: Mapped[bool] = mapped_column(default=False)
    duplicate_group_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return f"<Evidence id={self.id!r} category={self.evidence_category!r} status={self.validation_status!r}>"
