"""Unit tests for evidence validation rules."""
from __future__ import annotations

import pytest

from app.services.evidence.validator import EvidenceValidator


@pytest.fixture
def validator():
    return EvidenceValidator()


class TestEvidenceValidator:

    def test_valid_evidence_passes(self, validator):
        result = validator.validate(
            claim="The coffee is excellent and fresh.",
            source_passage="The coffee is excellent and fresh every morning.",
            evidence_category="customer_preference",
            source_category="review_platform",
            confidence=0.7,
            is_duplicate=False,
            fetch_status="fetched",
        )
        assert result.status == "valid"

    def test_blank_claim_is_invalid(self, validator):
        result = validator.validate(
            claim="   ",
            source_passage="Some passage",
            evidence_category="customer_preference",
            source_category="review_platform",
            confidence=0.7,
            is_duplicate=False,
            fetch_status="fetched",
        )
        assert result.status == "invalid"

    def test_low_confidence_is_invalid(self, validator):
        result = validator.validate(
            claim="Something happened.",
            source_passage="Something happened.",
            evidence_category="customer_preference",
            source_category="review_platform",
            confidence=0.1,
            is_duplicate=False,
            fetch_status="fetched",
        )
        assert result.status == "invalid"

    def test_medium_confidence_is_uncertain(self, validator):
        result = validator.validate(
            claim="The food is nice.",
            source_passage="The food is nice.",
            evidence_category="customer_preference",
            source_category="review_platform",
            confidence=0.35,
            is_duplicate=False,
            fetch_status="fetched",
        )
        assert result.status == "uncertain"

    def test_customer_complaint_from_news_is_uncertain(self, validator):
        """News articles are not customer voice – must be downgraded."""
        result = validator.validate(
            claim="Customers complained about the wait time.",
            source_passage="Customers complained about the wait time.",
            evidence_category="customer_complaint",
            source_category="news",
            confidence=0.7,
            is_duplicate=False,
            fetch_status="fetched",
        )
        assert result.status == "uncertain"
        assert any("news" in r.lower() or "customer source" in r.lower() for r in result.reasons)

    def test_duplicate_evidence_is_uncertain(self, validator):
        result = validator.validate(
            claim="Great coffee!",
            source_passage="Great coffee!",
            evidence_category="customer_preference",
            source_category="review_platform",
            confidence=0.7,
            is_duplicate=True,
            fetch_status="fetched",
        )
        assert result.status == "uncertain"

    def test_snippet_only_is_uncertain(self, validator):
        result = validator.validate(
            claim="Amazing service.",
            source_passage="Amazing service.",
            evidence_category="customer_preference",
            source_category="review_platform",
            confidence=0.7,
            is_duplicate=False,
            fetch_status="snippet_only",
        )
        assert result.status == "uncertain"

    def test_missing_source_passage_is_uncertain(self, validator):
        result = validator.validate(
            claim="The prices are reasonable.",
            source_passage=None,
            evidence_category="pricing",
            source_category="review_platform",
            confidence=0.6,
            is_duplicate=False,
            fetch_status="fetched",
        )
        assert result.status == "uncertain"

    def test_validation_reasons_always_present(self, validator):
        result = validator.validate(
            claim="Good food.",
            source_passage="Good food here.",
            evidence_category="customer_preference",
            source_category="review_platform",
            confidence=0.8,
            is_duplicate=False,
            fetch_status="fetched",
        )
        assert len(result.reasons) >= 1

    def test_official_website_customer_complaint_is_uncertain(self, validator):
        result = validator.validate(
            claim="Our customers love our service.",
            source_passage="Our customers love our service.",
            evidence_category="customer_preference",
            source_category="official_website",
            confidence=0.7,
            is_duplicate=False,
            fetch_status="fetched",
        )
        # Official website is not independent customer voice
        assert result.status == "uncertain"
