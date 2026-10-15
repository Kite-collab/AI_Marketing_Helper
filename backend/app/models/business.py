"""SQLAlchemy ORM model for Business."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import String, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(100), nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    target_customer: Mapped[str] = mapped_column(Text, nullable=False)
    products_services: Mapped[str] = mapped_column(Text, nullable=False)
    primary_goal: Mapped[str] = mapped_column(Text, nullable=False)

    # Optional fields
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    known_competitors: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_positioning: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_range: Mapped[str | None] = mapped_column(String(100), nullable=True)
    constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    additional_context: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    runs: Mapped[list["Run"]] = relationship("Run", back_populates="business", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Business id={self.id!r} name={self.name!r}>"
