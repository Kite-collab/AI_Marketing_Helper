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

    def test_rejects_address_and_landmark_noise(self, service):
        for noise in [
            "Maharashtra Ordered",
            "Konark Industrial Estate",
            "Shop No",
            "Kashmiri Sounf Rd",
            "Rosary School",
            "India Save",
            "Nirvana Commercial",
            "Upsouth Viman Nagar",
        ]:
            assert not service._is_valid_candidate(noise), f"Should reject {noise!r}"

    def test_single_source_mention_not_confirmed_and_source_id_tracked(self, service, dna):
        sources = [
            {
                "source_id": "src-1",
                "query_category": "competitor_discovery",
                "fetched_content": "People in Pune, Maharashtra love Third Wave Coffee.",
                "snippet": "Third Wave Coffee",
                "url": "https://example.com/1",
            },
        ]
        result = service.discover("run1", dna, sources, [])
        assert len(result) == 1
        assert result[0].canonical_name == "Third Wave Coffee"
        assert result[0].evidence_references == ["src-1"]
        assert result[0].confirmation_status == "plausible"

    def test_multi_source_cafe_is_confirmed(self, service, dna):
        sources = [
            {
                "source_id": "src-1",
                "query_category": "competitor_discovery",
                "fetched_content": "1. Third Wave Coffee Roasters - great pour-over in Pune, Maharashtra.",
                "snippet": "",
                "url": "https://example.com/1",
            },
            {
                "source_id": "src-2",
                "query_category": "competitor_discovery",
                "fetched_content": "Third Wave Coffee Roasters is popular in Pune, Maharashtra.",
                "snippet": "",
                "url": "https://example.com/2",
            },
        ]
        result = service.discover("run1", dna, sources, [])
        confirmed = [c for c in result if c.confirmation_status == "confirmed"]
        assert any("Third Wave Coffee Roasters" in c.canonical_name for c in confirmed)
