"""
Source ranking service.
Deterministic scoring with documented weights and configurable limits.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import List
from urllib.parse import urlparse

from app.schemas.business import BusinessDNA

logger = logging.getLogger(__name__)

# ── Scoring weights (must sum to 1.0) ─────────────────────────────────────────
# These weights reflect design choices:
# - Relevance to the specific business is most important
# - Source quality (review platform > generic blog) is second
# - Query relevance (was this result from a targeted query?) is third
# - Coverage (does it have actual content?) is fourth
# - Domain diversity (don't cluster on one site) is a soft penalty

WEIGHTS = {
    "business_relevance": 0.30,
    "source_quality":     0.25,
    "query_relevance":    0.20,
    "content_coverage":   0.15,
    "diversity_boost":    0.10,
}

# Source quality baseline scores per category
SOURCE_QUALITY_SCORES = {
    "review_platform":      1.0,
    "community_forum":      0.8,
    "official_website":     0.7,
    "news":                 0.7,
    "marketplace_directory": 0.6,
    "blog_editorial":       0.5,
    "social_platform":      0.4,
    "other":                0.2,
}

# Query category → relevance multiplier
QUERY_RELEVANCE = {
    "customer_reviews":     1.0,
    "competitor_discovery": 0.9,
    "business_identity":    0.8,
    "target_customer":      0.8,
    "pricing":              0.7,
    "market_trends":        0.6,
    "local_market":         0.6,
}


@dataclass
class ScoredSource:
    source_id: str
    url: str
    domain: str
    title: str | None
    source_category: str
    query_category: str
    snippet: str | None
    business_relevance: float
    source_quality: float
    query_relevance: float
    content_coverage: float
    diversity_boost: float
    final_score: float
    score_breakdown: dict


class SourceRanker:
    """
    Ranks and selects sources using transparent, configurable weights.
    Avoids selecting many duplicate pages from the same domain.
    """

    MAX_PER_DOMAIN = 3  # Soft cap on sources per domain

    def rank_and_select(
        self,
        sources: list[dict],
        dna: BusinessDNA,
        max_sources: int = 40,
    ) -> list[ScoredSource]:
        """
        Score and select the top sources.
        `sources` must each have: source_id, url, domain, title, source_category,
                                   query_category, snippet.
        """
        scored: list[ScoredSource] = []
        for s in sources:
            scored.append(self._score(s, dna))

        # Sort descending
        scored.sort(key=lambda x: x.final_score, reverse=True)

        # Domain diversity enforcement
        domain_counts: dict[str, int] = {}
        selected: list[ScoredSource] = []
        for s in scored:
            count = domain_counts.get(s.domain, 0)
            if count < self.MAX_PER_DOMAIN:
                selected.append(s)
                domain_counts[s.domain] = count + 1
            if len(selected) >= max_sources:
                break

        logger.info("SourceRanker: %d candidates → %d selected (max %d)",
                    len(scored), len(selected), max_sources)
        return selected

    def _score(self, s: dict, dna: BusinessDNA) -> ScoredSource:
        url = s.get("url", "")
        domain = s.get("domain", "") or self._extract_domain(url)
        title = s.get("title", "") or ""
        snippet = s.get("snippet", "") or ""
        source_category = s.get("source_category", "other")
        query_category = s.get("query_category", "market_trends")

        # ── Business relevance ────────────────────────────────────────────────
        name_lower = dna.name.lower()
        location_lower = dna.location.lower()
        combined = (title + " " + snippet + " " + url).lower()
        combined_norm = re.sub(r"[^a-z0-9\s]", " ", combined)
        name_norm = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", name_lower)).strip()
        name_tokens = [tok.rstrip("s") for tok in name_norm.split() if len(tok) >= 3]

        domain_tokens = self._extract_keywords(f"{dna.industry} {dna.products_services}")
        location_tokens = self._extract_keywords(location_lower)

        has_name = (
            (name_lower in combined)
            or (bool(name_norm) and name_norm in combined_norm)
            or (
                len(name_tokens) >= 2
                and all(tok in combined_norm for tok in name_tokens)
            )
        )
        domain_hits = sum(1 for tok in domain_tokens if tok in combined)
        loc_hit = location_lower in combined or any(tok in combined for tok in location_tokens)

        br = 0.0
        if has_name:
            br += 0.5
        if domain_tokens:
            br += min(0.4, 0.4 * (domain_hits / min(len(domain_tokens), 4)))
        elif dna.industry.lower() in combined:
            br += 0.3
        # Prioritize local matches when the source also matches the business or domain
        if loc_hit and (has_name or domain_hits > 0):
            br += 0.2
        br = min(br, 1.0)

        # ── Source quality ─────────────────────────────────────────────────────
        sq = SOURCE_QUALITY_SCORES.get(source_category, 0.2)

        # ── Query relevance ────────────────────────────────────────────────────
        qr = QUERY_RELEVANCE.get(query_category, 0.5)

        # ── Content coverage ───────────────────────────────────────────────────
        snippet_len = len(snippet)
        cc = min(snippet_len / 500, 1.0)  # Saturates at 500 chars

        # ── Diversity boost (placeholder; applied during selection) ────────────
        db = 1.0  # Will be reduced at selection time via domain cap

        final = (
            WEIGHTS["business_relevance"] * br +
            WEIGHTS["source_quality"] * sq +
            WEIGHTS["query_relevance"] * qr +
            WEIGHTS["content_coverage"] * cc +
            WEIGHTS["diversity_boost"] * db
        )

        breakdown = {
            "business_relevance": round(br, 3),
            "source_quality": round(sq, 3),
            "query_relevance": round(qr, 3),
            "content_coverage": round(cc, 3),
            "final_score": round(final, 3),
            "weights": WEIGHTS,
        }

        return ScoredSource(
            source_id=s.get("source_id", ""),
            url=url,
            domain=domain,
            title=title or None,
            source_category=source_category,
            query_category=query_category,
            snippet=snippet or None,
            business_relevance=br,
            source_quality=sq,
            query_relevance=qr,
            content_coverage=cc,
            diversity_boost=db,
            final_score=final,
            score_breakdown=breakdown,
        )

    def _extract_keywords(self, text: str) -> list[str]:
        """Extract meaningful lowercase tokens for relevance matching."""
        stopwords = {"and", "the", "for", "with", "from", "near", "best", "top", "india"}
        tokens = [
            tok.strip(".,;:()[]{}\"'").lower()
            for tok in text.replace("/", " ").replace(",", " ").split()
        ]
        return list(dict.fromkeys(t for t in tokens if len(t) >= 3 and t not in stopwords))

    def _extract_domain(self, url: str) -> str:
        try:
            return urlparse(url).netloc.lower().lstrip("www.")
        except Exception:
            return ""
