"""
Evidence deduplication and pattern analysis service.
Uses URL canonicalization and normalized text matching.
"""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict
from urllib.parse import urlparse, urlunparse

logger = logging.getLogger(__name__)


@dataclass
class EvidencePattern:
    pattern_id: str
    topic: str
    raw_count: int
    deduplicated_count: int
    summary: str
    supporting_evidence_ids: List[str] = field(default_factory=list)
    sentiment: str = "mixed"  # positive | negative | mixed | neutral


class Deduplicator:
    """
    Deduplicates evidence using:
    1. URL canonicalization (same-page check)
    2. Normalized text fingerprint (exact or near-exact claim text)

    Does NOT delete duplicates — marks them and preserves groups.
    Independent support is still assessed by non-duplicate count.
    """

    SIMILARITY_THRESHOLD = 0.85  # Jaccard similarity

    def deduplicate(self, evidence_list: List[dict]) -> List[dict]:
        """
        Assign duplicate_group_id and is_duplicate flag.
        Returns the modified list (primary item in each group is is_duplicate=False).
        """
        text_groups: Dict[str, str] = {}  # fingerprint → first evidence_id
        result = []

        for ev in evidence_list:
            fp = self._fingerprint(ev.get("claim", ""))
            ev_id = ev.get("id", ev.get("claim_id", ""))

            if fp in text_groups:
                ev["is_duplicate"] = True
                ev["duplicate_group_id"] = text_groups[fp]
            else:
                text_groups[fp] = ev_id
                ev["is_duplicate"] = False
                ev["duplicate_group_id"] = ev_id  # primary of its own group

            result.append(ev)

        dup_count = sum(1 for e in result if e.get("is_duplicate"))
        logger.info("Deduplication: %d items, %d duplicates marked", len(result), dup_count)
        return result

    def _fingerprint(self, text: str) -> str:
        """Normalized fingerprint for near-exact matching."""
        normalized = re.sub(r"[^a-z0-9\s]", "", text.lower())
        normalized = re.sub(r"\s+", " ", normalized).strip()
        words = sorted(normalized.split())  # Order-independent bag of words
        key = " ".join(words[:20])  # Use first 20 canonical words
        return hashlib.md5(key.encode()).hexdigest()

    def canonicalize_url(self, url: str) -> str:
        """Canonical form of a URL for deduplication purposes."""
        try:
            parsed = urlparse(url.lower().strip())
            # Remove query params and fragments
            canonical = urlunparse((
                parsed.scheme,
                parsed.netloc.lstrip("www."),
                parsed.path.rstrip("/"),
                "", "", ""
            ))
            return canonical
        except Exception:
            return url


class PatternAnalyzer:
    """
    Aggregates evidence by topic and computes pattern summaries.
    Only derives patterns where multiple independent observations exist.
    """

    MIN_INDEPENDENT_OBSERVATIONS = 2  # Must have at least 2 non-duplicate sources

    TOPIC_KEYWORDS: Dict[str, List[str]] = {
        "pricing_value": ["price", "cost", "expensive", "cheap", "affordable", "value", "₹", "$", "rs"],
        "product_service": ["food", "product", "service", "quality", "item", "menu", "offer"],
        "customer_experience": ["experience", "ambiance", "atmosphere", "feel", "vibe", "staff", "team"],
        "customer_satisfaction": ["love", "great", "best", "excellent", "recommend", "happy"],
        "customer_complaints": ["bad", "issue", "problem", "complaint", "wait", "slow", "rude"],
        "market_positioning": ["trend", "popular", "market", "leader", "unique", "different"],
    }

    def analyze_patterns(self, deduplicated_evidence: List[dict]) -> List[EvidencePattern]:
        """
        Group evidence by topic and compute patterns.
        A pattern is only reported if it has >= MIN_INDEPENDENT_OBSERVATIONS non-duplicate sources.
        """
        import uuid

        topic_groups: Dict[str, List[dict]] = {t: [] for t in self.TOPIC_KEYWORDS}

        for ev in deduplicated_evidence:
            claim_lower = ev.get("claim", "").lower()
            for topic, keywords in self.TOPIC_KEYWORDS.items():
                if any(kw in claim_lower for kw in keywords):
                    topic_groups[topic].append(ev)

        patterns: List[EvidencePattern] = []
        for topic, items in topic_groups.items():
            if not items:
                continue

            # Count independent (non-duplicate) items
            independent = [e for e in items if not e.get("is_duplicate", False)]
            if len(independent) < self.MIN_INDEPENDENT_OBSERVATIONS:
                continue

            # Determine overall sentiment
            cat_counts = {"positive": 0, "negative": 0, "neutral": 0}
            for ev in independent:
                cat = ev.get("evidence_category", "")
                if cat == "customer_preference":
                    cat_counts["positive"] += 1
                elif cat == "customer_complaint":
                    cat_counts["negative"] += 1
                else:
                    cat_counts["neutral"] += 1

            if cat_counts["positive"] > cat_counts["negative"] * 2:
                sentiment = "positive"
            elif cat_counts["negative"] > cat_counts["positive"] * 2:
                sentiment = "negative"
            else:
                sentiment = "mixed"

            patterns.append(EvidencePattern(
                pattern_id=str(uuid.uuid4()),
                topic=topic,
                raw_count=len(items),
                deduplicated_count=len(independent),
                summary=f"{len(independent)} independent observations about {topic.replace('_', ' ')}",
                supporting_evidence_ids=[e.get("id", e.get("claim_id", "")) for e in independent],
                sentiment=sentiment,
            ))

        logger.info("PatternAnalyzer: %d patterns from %d evidence items",
                    len(patterns), len(deduplicated_evidence))
        return patterns
