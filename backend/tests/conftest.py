"""Shared pytest fixtures."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.schemas.business import BusinessDNA


# ── In-memory SQLite for tests ─────────────────────────────────────────────────

@pytest.fixture(scope="function")
def db_session():
    """Provides an isolated in-memory SQLite session per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    # Import models so they register with Base
    from app.models import business, run, evidence, source  # noqa: F401
    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sample_dna() -> BusinessDNA:
    return BusinessDNA(
        name="Cafe Aroma",
        industry="cafe",
        location="Pune, Maharashtra",
        target_customer="young professionals and students",
        products_services="specialty coffee, pastries, light meals",
        primary_goal="increase customer retention and grow online presence",
        known_competitors="Starbucks, Third Wave Coffee",
        price_range="₹100-₹500",
    )


@pytest.fixture
def sample_dna_b() -> BusinessDNA:
    """Second distinct business for isolation tests."""
    return BusinessDNA(
        name="Sparkle Salon",
        industry="beauty salon",
        location="Mumbai, Maharashtra",
        target_customer="women aged 25-45",
        products_services="haircut, coloring, spa treatments",
        primary_goal="expand clientele and improve service quality",
    )
