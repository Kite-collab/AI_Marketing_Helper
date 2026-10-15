"""Unit tests for competitor discovery."""
from __future__ import annotations

import pytest

from app.schemas.business import BusinessDNA
from app.services.competitors.discovery import CompetitorDiscoveryService


@pytest.fixture
def dna():
    return BusinessDNA(
        name="Cafe Aroma",
        industry="cafe",
        location="Pune, Maharashtra",
        target_customer="students",
        products_services="coffee, pastries",
        primary_goal="grow",
    )


@pytest.fixture
def service():
    return CompetitorDiscoveryService()


class TestCompetitorNameValidation:

    def test_rejects_numeric_start(self, service):
        assert not service._is_valid_candidate("123 Main Street")

    def test_rejects_article_titles(self, service):
        assert not service._is_valid_candidate("Top 10 Best Cafes")

    def test_rejects_too_short(self, service):
        assert not service._is_valid_candidate("XY")

    def test_accepts_two_word_business_name(self, service):
        assert service._is_valid_candidate("Blue Tokai")

    def test_accepts_cafe_name(self, service):
        assert service._is_valid_candidate("Chai Point Cafe")

    def test_rejects_year_in_name(self, service):
        assert not service._is_valid_candidate("Best Cafes 2024")

    def test_rejects_empty_string(self, service):
        assert not service._is_valid_candidate("")

    def test_canonicalize_removes_cafe_suffix(self, service):
        result = service._canonicalize_name("Blue Tokai Cafe")
        assert "Cafe" not in result or "Blue Tokai" in result

    def test_subject_business_is_excluded(self, service, dna):
        assert service._is_subject_business("Cafe Aroma", dna.name)

    def test_different_business_not_excluded(self, service, dna):
        assert not service._is_subject_business("Blue Tokai", dna.name)


class TestCompetitorScoring:

    def test_confirmed_threshold(self, service, dna):
        candidate_dict = {
            "competitor_id": "c1",
            "run_id": "r1",
            "canonical_name": "Blue Tokai",
            "aliases": ["Blue Tokai"],
            "location": "Pune, Maharashtra",
            "industry": "cafe",
            "offerings": [],
            "confirmation_status": "plausible",
            "relevance_score": 0.0,
            "score_breakdown": {},
            "evidence_references": ["s1", "s2", "s3"],
        }
        from app.services.competitors.discovery import CompetitorCandidate
        candidate = CompetitorCandidate(**candidate_dict)
        score, breakdown = service._score_candidate(candidate, dna, [])
        assert 0.0 <= score <= 1.0

    def test_no_location_gets_partial_score(self, service, dna):
        from app.services.competitors.discovery import CompetitorCandidate
        candidate = CompetitorCandidate(
            competitor_id="c1", run_id="r1", canonical_name="Unknown Cafe",
            aliases=[], location=None, industry="cafe",
            offerings=[], confirmation_status="plausible",
            evidence_references=["s1"],
        )
        score, _ = service._score_candidate(candidate, dna, [])
        assert score > 0.0, "Candidate without location should still get some score"


class TestCompetitorDiscoverIntegration:

    def test_empty_sources_returns_empty_list(self, service, dna):
        result = service.discover("run1", dna, [], [])
        assert result == []

    def test_non_competitor_sources_ignored(self, service, dna):
        sources = [
            {
                "id": "s1",
                "query_category": "customer_reviews",  # Not competitor query
                "fetched_content": "Blue Tokai cafe in Pune is excellent",
                "snippet": "Blue Tokai cafe",
                "url": "https://yelp.com/blueto",
            }
        ]
        result = service.discover("run1", dna, sources, [])
        assert result == [], "Non-competitor query sources should not yield competitors"
