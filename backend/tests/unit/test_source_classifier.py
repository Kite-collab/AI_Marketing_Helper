"""Unit tests for source classification."""
from __future__ import annotations

import pytest

from app.services.research.source_classifier import SourceClassifier


@pytest.fixture
def classifier():
    return SourceClassifier()


class TestSourceClassification:

    def test_yelp_is_review_platform(self, classifier):
        r = classifier.classify("https://www.yelp.com/biz/cafe-aroma-pune")
        assert r.source_category == "review_platform"

    def test_google_maps_is_review_platform(self, classifier):
        r = classifier.classify("https://maps.google.com/place/cafe-aroma")
        assert r.source_category == "review_platform"

    def test_tripadvisor_is_review_platform(self, classifier):
        r = classifier.classify("https://www.tripadvisor.com/Restaurant_Review")
        assert r.source_category == "review_platform"

    def test_zomato_is_review_platform(self, classifier):
        r = classifier.classify("https://www.zomato.com/pune/cafe-aroma")
        assert r.source_category == "review_platform"

    def test_reddit_is_community_forum(self, classifier):
        r = classifier.classify("https://www.reddit.com/r/pune/cafe_recommendations")
        assert r.source_category == "community_forum"

    def test_instagram_is_social_platform(self, classifier):
        r = classifier.classify("https://www.instagram.com/cafearoma.pune")
        assert r.source_category == "social_platform"

    def test_news_domain_is_news(self, classifier):
        r = classifier.classify("https://economictimes.indiatimes.com/industry/news/cafe-market")
        assert r.source_category == "news"

    def test_blog_path_is_blog_editorial(self, classifier):
        r = classifier.classify("https://somesite.com/blog/best-cafes-pune")
        assert r.source_category == "blog_editorial"

    def test_unknown_domain_is_other(self, classifier):
        r = classifier.classify("https://totally-unknown-site-xyz.com/page")
        assert r.source_category == "other"

    def test_classification_has_rationale(self, classifier):
        r = classifier.classify("https://www.yelp.com/biz/test")
        assert r.rationale, "Classification must have a rationale"
        assert len(r.signals) > 0

    def test_customer_voice_review_platform(self, classifier):
        assert classifier.is_customer_voice_source("review_platform") is True

    def test_customer_voice_community_forum(self, classifier):
        assert classifier.is_customer_voice_source("community_forum") is True

    def test_not_customer_voice_news(self, classifier):
        assert classifier.is_customer_voice_source("news") is False

    def test_not_customer_voice_official_website(self, classifier):
        assert classifier.is_customer_voice_source("official_website") is False

    def test_not_customer_voice_blog(self, classifier):
        assert classifier.is_customer_voice_source("blog_editorial") is False

    def test_invalid_url_returns_other(self, classifier):
        r = classifier.classify("not-a-url")
        assert r.source_category in ("other", "blog_editorial")

    def test_indian_and_b2b_review_domains_classified(self, classifier):
        assert classifier.classify("https://www.google.co.in/maps/place/foo").source_category == "review_platform"
        assert classifier.classify("https://www.indiamart.com/proddetail/foo").source_category == "review_platform"
        assert classifier.classify("https://www.mouthshut.com/product-reviews/foo").source_category == "review_platform"

    def test_review_path_or_title_classified_as_review_platform(self, classifier):
        r1 = classifier.classify("https://localdirectory.example/pune/cafe-aroma/reviews")
        r2 = classifier.classify("https://localdirectory.example/place/123", title="Cafe Aroma Customer Reviews & Ratings")
        assert r1.source_category == "review_platform"
        assert r2.source_category == "review_platform"
