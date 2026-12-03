"""Unit tests for strategy engine and validator."""
from __future__ import annotations

import pytest

from app.schemas.business import BusinessDNA
from app.services.strategy.engine import StrategyEngine, Recommendation
from app.services.strategy.validator import StrategyValidator


@pytest.fixture
def dna():
    return BusinessDNA(
        name="Cafe Aroma",
        industry="cafe",
        location="Pune",
        target_customer="students",
        products_services="coffee",
        primary_goal="increase retention",
    )


@pytest.fixture
def engine():
    return StrategyEngine()


@pytest.fixture
def validator():
    return StrategyValidator()


def _make_evidence(category: str, status: str = "valid", source_cat: str = "review_platform",
                   is_dup: bool = False, ev_id: str = "e1") -> dict:
    return {
        "id": ev_id,
        "claim": f"Sample claim for {category}",
        "evidence_category": category,
        "validation_status": status,
        "source_category": source_cat,
        "is_duplicate": is_dup,
        "confidence": 0.7,
    }


class TestStrategyEngine:

    def test_no_evidence_no_customer_experience_recommendation(self, engine, dna):
        recs = engine.generate_recommendations(
            "run1", dna,
            customer_intelligence={"what_customers_dislike": [], "aspect_sentiments": [],
                                   "what_customers_like": []},
            competitors=[],
            evidence_list=[],
            opportunities=[],
            rag_contexts={},
        )
        # No customer complaint evidence → no customer_experience recommendation
        ce_recs = [r for r in recs if r.category == "customer_experience"]
        assert len(ce_recs) == 0

    def test_customer_experience_requires_min_complaints(self, engine, dna):
        """Only 1 complaint (below min) should not trigger recommendation."""
        evidence = [_make_evidence("customer_complaint", "valid", ev_id="e1")]
        recs = engine.generate_recommendations(
            "run1", dna,
            customer_intelligence={
                "what_customers_dislike": ["slow service"],
                "aspect_sentiments": [{"aspect": "Service", "sentiment": "negative",
                                       "mentions": 1, "evidence_ids": ["e1"]}],
                "what_customers_like": [],
            },
            competitors=[],
            evidence_list=evidence,
            opportunities=[],
            rag_contexts={},
        )
        ce_recs = [r for r in recs if r.category == "customer_experience"]
        # With min=2 and only 1 complaint, should be 0
        assert len(ce_recs) == 0

    def test_sufficient_complaints_generate_recommendation(self, engine, dna):
        evidence = [
            _make_evidence("customer_complaint", "valid", ev_id=f"e{i}")
            for i in range(3)
        ]
        recs = engine.generate_recommendations(
            "run1", dna,
            customer_intelligence={
                "what_customers_dislike": ["slow service", "bad wifi"],
                "aspect_sentiments": [{"aspect": "Service", "sentiment": "negative",
                                       "mentions": 3, "evidence_ids": ["e0", "e1", "e2"]}],
                "what_customers_like": [],
            },
            competitors=[],
            evidence_list=evidence,
            opportunities=[],
            rag_contexts={},
        )
        ce_recs = [r for r in recs if r.category == "customer_experience"]
        assert len(ce_recs) == 1

    def test_all_recommendations_have_required_fields(self, engine, dna):
        evidence = [_make_evidence("customer_complaint", "valid", ev_id=f"e{i}") for i in range(3)]
        recs = engine.generate_recommendations(
            "run1", dna,
            customer_intelligence={
                "what_customers_dislike": ["slow service"],
                "aspect_sentiments": [{"aspect": "Service", "sentiment": "negative",
                                       "mentions": 3, "evidence_ids": ["e0", "e1", "e2"]}],
                "what_customers_like": [],
            },
            competitors=[],
            evidence_list=evidence,
            opportunities=[],
            rag_contexts={},
        )
        for rec in recs:
            assert rec.recommendation_id
            assert rec.title
            assert rec.action
            assert rec.rationale
            assert rec.category in {"positioning", "targeting", "differentiation",
                                     "pricing", "customer_experience", "channels"}

    def test_b2b_market_trends_generate_channels_and_targeting(self, engine):
        b2b_dna = BusinessDNA(
            name="Savitri Automation",
            industry="Manufacturing / Industrial Automation",
            location="Pune, Maharashtra, India",
            target_customer="Automobile manufacturers, engineering firms",
            products_services="Precision die design, aluminium pressure die casting dies",
            primary_goal="Increase B2B customer acquisition and enquiries",
        )
        evidence = [
            _make_evidence("market_trend", "valid", source_cat="news", ev_id=f"m{i}")
            for i in range(3)
        ]
        recs = engine.generate_recommendations(
            "run_b2b", b2b_dna,
            customer_intelligence={"what_customers_dislike": [], "aspect_sentiments": [],
                                   "what_customers_like": []},
            competitors=[],
            evidence_list=evidence,
            opportunities=[],
            rag_contexts={},
        )
        categories = {r.category for r in recs}
        assert "channels" in categories
        assert "targeting" in categories

    def test_customer_intelligence_filters_retail_noise_for_b2b(self):
        from app.services.evidence.customer_intelligence import CustomerIntelligenceService
        b2b_dna = BusinessDNA(
            name="Savitri Automation",
            industry="Manufacturing / Industrial Automation",
            location="Pune, India",
            target_customer="Automobile manufacturers",
            products_services="Precision die design, die casting dies",
            primary_goal="Generate B2B enquiries",
        )
        ci = CustomerIntelligenceService().analyze("run_noise", [
            {
                "id": "n1",
                "claim": "Best shopping experience with top-brand outlets in Pimpri-Chinchwad.",
                "evidence_category": "customer_preference",
                "source_category": "review_platform",
                "validation_status": "valid",
                "is_duplicate": False,
            },
            {
                "id": "n2",
                "claim": "Savitri Automation delivers consistent precision tooling quality.",
                "evidence_category": "customer_preference",
                "source_category": "review_platform",
                "validation_status": "valid",
                "is_duplicate": False,
            },
        ], dna=b2b_dna)
        assert len(ci.what_customers_like) == 1
        assert "Savitri Automation" in ci.what_customers_like[0]

    def test_extractor_keeps_priced_reviews_and_short_review_snippets(self):
        from app.services.evidence.extractor import EvidenceExtractor
        extractor = EvidenceExtractor()
        claims = extractor.extract_from_text(
            "Great coffee for Rs. 200! | Overpriced and slow service.",
            source_category="review_platform",
            is_fetched_page=False,
        )
        categories = {c.evidence_category for c in claims}
        assert "customer_preference" in categories
        assert "customer_complaint" in categories

    def test_page_fetcher_detects_js_block_shell(self):
        from app.services.research.page_fetcher import PageFetcher
        fetcher = PageFetcher()
        assert fetcher._is_blocked_or_empty("Please enable JavaScript and cookies to continue.")
        assert not fetcher._is_blocked_or_empty("A" * 250)


class TestStrategyValidator:

    def test_valid_recommendation_is_approved(self, validator):
        rec = Recommendation(
            recommendation_id="r1",
            run_id="run1",
            category="customer_experience",
            title="Fix Wait Times",
            action="Hire additional staff during peak hours based on customer feedback.",
            rationale="3 independent complaints about slow service were found.",
            goal_alignment="Directly supports retention goal.",
            supporting_evidence_ids=["e1", "e2"],
            limitations="Based on online reviews only.",
            confidence_label="medium",
        )
        outcome = validator.validate(rec, {"e1", "e2", "e3"})
        assert outcome.status == "approved"

    def test_missing_title_is_rejected(self, validator):
        rec = Recommendation(
            recommendation_id="r1",
            run_id="run1",
            category="customer_experience",
            title="",
            action="Do something.",
            rationale="Some reason.",
            goal_alignment="Goal alignment.",
            supporting_evidence_ids=["e1"],
            limitations="Some limitations.",
            confidence_label="low",
        )
        outcome = validator.validate(rec, {"e1"})
        assert outcome.status == "rejected"

    def test_no_evidence_ids_is_rejected(self, validator):
        rec = Recommendation(
            recommendation_id="r1",
            run_id="run1",
            category="positioning",
            title="Improve positioning",
            action="Rewrite your marketing copy.",
            rationale="No evidence.",
            goal_alignment="Maybe.",
            supporting_evidence_ids=[],
            limitations="None.",
            confidence_label="low",
        )
        outcome = validator.validate(rec, set())
        assert outcome.status == "rejected"

    def test_unknown_category_needs_review(self, validator):
        rec = Recommendation(
            recommendation_id="r1",
            run_id="run1",
            category="magic_marketing",
            title="Do magic",
            action="Wave a wand.",
            rationale="Magic works.",
            goal_alignment="Aligned.",
            supporting_evidence_ids=["e1"],
            limitations="Magic may not be real.",
            confidence_label="low",
        )
        outcome = validator.validate(rec, {"e1"})
        assert outcome.status in ("needs_review", "rejected")

    def test_missing_limitations_needs_review(self, validator):
        rec = Recommendation(
            recommendation_id="r1",
            run_id="run1",
            category="pricing",
            title="Adjust prices",
            action="Lower your prices by 10%.",
            rationale="Pricing evidence found.",
            goal_alignment="Growth goal.",
            supporting_evidence_ids=["e1"],
            limitations="",  # Missing!
            confidence_label="low",
        )
        outcome = validator.validate(rec, {"e1"})
        assert outcome.status == "needs_review"
