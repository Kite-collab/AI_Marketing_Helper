"""
Source classification service.
Uses explicit, inspectable rules – NOT a trained ML classifier.
Classification is based on domain patterns and URL structure.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# ── Known domain patterns ──────────────────────────────────────────────────────

REVIEW_DOMAINS = {
    "google.com", "google.co.in", "maps.google.com", "yelp.com",
    "tripadvisor.com", "tripadvisor.in", "trustpilot.com", "trustradius.com",
    "g2.com", "capterra.com", "getapp.com", "glassdoor.com", "glassdoor.co.in",
    "indeed.com", "ambitionbox.com", "mouthshut.com", "zomato.com", "zomato.in",
    "swiggy.com", "magicpin.in", "justdial.com", "justdial.in", "sulekha.com",
    "urbanclap.com", "urbanclapmerchant.com", "practo.com", "eazydiner.com",
    "dineout.co.in", "dineout.in", "indiamart.com", "tradeindia.com",
    "restaurantguru.com", "wanderlog.com", "foursquare.com", "birdeye.com",
    "sitejabber.com", "reviews.io", "bbb.org",
}

MARKETPLACE_DOMAINS = {
    "amazon.com", "amazon.in", "flipkart.com", "myntra.com",
    "nykaa.com", "meesho.com", "snapdeal.com", "paytmmall.com",
    "shopify.com", "etsy.com", "ebay.com",
}

COMMUNITY_DOMAINS = {
    "reddit.com", "quora.com", "stackexchange.com", "stackoverflow.com",
    "community.google.com", "medium.com", "substack.com",
}

NEWS_DOMAINS = {
    "bbc.com", "cnn.com", "reuters.com", "bloomberg.com", "forbes.com",
    "techcrunch.com", "economictimes.indiatimes.com", "livemint.com",
    "hindustantimes.com", "thehindu.com", "ndtv.com", "timesofindia.com",
    "inc.com", "entrepreneur.com", "businessinsider.com",
}

SOCIAL_DOMAINS = {
    "instagram.com", "facebook.com", "twitter.com", "x.com",
    "linkedin.com", "youtube.com", "tiktok.com", "pinterest.com",
    "threads.net",
}

NEWS_PATH_PATTERNS = [
    r"/news/", r"/article/", r"/story/", r"/press-release/", r"/press/",
]

BLOG_PATH_PATTERNS = [
    r"/blog/", r"/post/", r"/posts/", r"/insights/", r"/resources/",
]

REVIEW_PATH_PATTERNS = [
    r"/reviews?\b", r"/customer-reviews?\b", r"/ratings?\b",
]


@dataclass
class ClassificationResult:
    source_category: str
    rationale: str
    signals: list[str]


class SourceClassifier:
    """
    Classifies a URL into one of:
    - official_website
    - review_platform
    - marketplace_directory
    - community_forum
    - news
    - blog_editorial
    - social_platform
    - other

    Rules are explicit and testable. No ML.
    """

    def classify(self, url: str, title: str | None = None) -> ClassificationResult:
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower().lstrip("www.")
            path = parsed.path.lower()
        except Exception:
            return ClassificationResult("other", "URL parse failed", [])

        signals: list[str] = []
        category = "other"

        # ── Social platform ────────────────────────────────────────────────────
        if self._domain_match(domain, SOCIAL_DOMAINS):
            category = "social_platform"
            signals.append(f"domain {domain!r} is a known social platform")

        # ── Review platform ────────────────────────────────────────────────────
        elif self._domain_match(domain, REVIEW_DOMAINS):
            category = "review_platform"
            signals.append(f"domain {domain!r} is a known review/directory platform")

        # ── Marketplace / directory ────────────────────────────────────────────
        elif self._domain_match(domain, MARKETPLACE_DOMAINS):
            category = "marketplace_directory"
            signals.append(f"domain {domain!r} is a known marketplace")

        # ── Community / forum ──────────────────────────────────────────────────
        elif self._domain_match(domain, COMMUNITY_DOMAINS):
            category = "community_forum"
            signals.append(f"domain {domain!r} is a community/forum platform")

        # ── News ───────────────────────────────────────────────────────────────
        elif self._domain_match(domain, NEWS_DOMAINS):
            category = "news"
            signals.append(f"domain {domain!r} is a known news outlet")

        else:
            # Path-based rules
            if any(re.search(p, path) for p in NEWS_PATH_PATTERNS):
                category = "news"
                signals.append(f"URL path matches news pattern")
            elif any(re.search(p, path) for p in BLOG_PATH_PATTERNS):
                category = "blog_editorial"
                signals.append(f"URL path matches blog pattern")
            elif any(re.search(p, path) for p in REVIEW_PATH_PATTERNS) or (
                title and re.search(r"\b(reviews?|ratings?|testimonials|customer feedback)\b", title, re.IGNORECASE)
            ):
                category = "review_platform"
                signals.append("URL path or title indicates customer reviews")
            else:
                category = "other"
                signals.append("No specific domain or path match; classified as other")

        rationale = "; ".join(signals)
        logger.debug("classify(%r) → %s | %s", url[:80], category, rationale)
        return ClassificationResult(
            source_category=category,
            rationale=rationale,
            signals=signals,
        )

    def _domain_match(self, domain: str, domain_set: set) -> bool:
        """Check if domain or any parent domain is in the set."""
        parts = domain.split(".")
        for i in range(len(parts)):
            candidate = ".".join(parts[i:])
            if candidate in domain_set:
                return True
        return False

    def is_customer_voice_source(self, source_category: str) -> bool:
        """
        Indicates whether a source category is appropriate for customer voice analysis.
        News articles, official websites, and blog editorials are NOT customer voice.
        """
        return source_category in {
            "review_platform",
            "community_forum",
            "social_platform",
        }
