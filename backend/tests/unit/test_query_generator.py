"""Unit tests for query generation."""
from __future__ import annotations

import pytest

from app.services.research.query_generator import QueryGenerator
from app.schemas.business import BusinessDNA


@pytest.fixture
def generator():
    return QueryGenerator()


@pytest.fixture
def dna():
    return BusinessDNA(
        name="Cafe Aroma",
        industry="cafe",
        location="Pune, Maharashtra",
        target_customer="young professionals",
        products_services="specialty coffee, pastries",
        primary_goal="increase foot traffic",
    )


class TestQueryGenerator:

    def test_generates_queries(self, generator, dna):
        queries = generator.generate(dna)
        assert len(queries) > 0

    def test_respects_max_limit(self, generator, dna):
        from app.core.config import settings
        queries = generator.generate(dna)
        assert len(queries) <= settings.max_queries_per_run

    def test_no_duplicate_queries(self, generator, dna):
        queries = generator.generate(dna)
        texts = [q.query.lower().strip() for q in queries]
        assert len(texts) == len(set(texts)), "Duplicate queries detected"

    def test_all_queries_have_category(self, generator, dna):
        queries = generator.generate(dna)
        for q in queries:
            assert q.category, f"Query missing category: {q.query!r}"
            assert q.purpose, f"Query missing purpose: {q.query!r}"

    def test_queries_contain_business_name(self, generator, dna):
        queries = generator.generate(dna)
        name_queries = [q for q in queries if "cafe aroma" in q.query.lower()]
        assert len(name_queries) >= 1, "At least one query should reference business name"

    def test_queries_contain_location(self, generator, dna):
        queries = generator.generate(dna)
        location_queries = [q for q in queries if "pune" in q.query.lower()]
        assert len(location_queries) >= 2

    def test_competitor_query_uses_known_competitors(self, generator):
        dna = BusinessDNA(
            name="My Cafe",
            industry="cafe",
            location="Delhi",
            target_customer="office workers",
            products_services="coffee",
            primary_goal="grow",
            known_competitors="Starbucks, Blue Tokai",
        )
        queries = generator.generate(dna)
        query_texts = " ".join(q.query.lower() for q in queries)
        assert "starbucks" in query_texts or "blue tokai" in query_texts

    def test_queries_have_unique_ids(self, generator, dna):
        queries = generator.generate(dna)
        ids = [q.query_id for q in queries]
        assert len(ids) == len(set(ids)), "Query IDs must be unique"

    def test_different_business_different_queries(self, generator):
        dna1 = BusinessDNA(
            name="Cafe Aroma", industry="cafe", location="Pune",
            target_customer="students", products_services="coffee", primary_goal="grow",
        )
        dna2 = BusinessDNA(
            name="Sparkle Salon", industry="salon", location="Mumbai",
            target_customer="women", products_services="haircut", primary_goal="expand",
        )
        q1 = {q.query for q in generator.generate(dna1)}
        q2 = {q.query for q in generator.generate(dna2)}
        assert q1 != q2, "Different businesses should produce different queries"

    def test_b2b_long_location_uses_short_location_and_offerings(self, generator):
        dna = BusinessDNA(
            name="Savitri Automation",
            industry="Manufacturing / Industrial Automation",
            location="MIDC Pimpri, Pimpri-Chinchwad, Pune, Maharashtra, India",
            target_customer="Automobile manufacturers",
            products_services="Precision die design, aluminium pressure die casting dies, machining",
            primary_goal="Increase B2B customer acquisition and industrial enquiries",
        )
        queries = generator.generate(dna)
        joined = " ".join(q.query.lower() for q in queries)
        assert "precision die design" in joined
        assert "pune" in joined
        assert "midc pimpri, pimpri-chinchwad, pune, maharashtra, india" not in joined
