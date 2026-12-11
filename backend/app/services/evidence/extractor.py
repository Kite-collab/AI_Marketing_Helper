"""
Evidence extraction service.
Uses deterministic NLP (regex + keyword patterns) for rule-based extraction.
LLM-extracted claims are clearly labeled and source passage is preserved.
"""
from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger(__name__)

# ── Keyword patterns per evidence category ─────────────────────────────────────

POSITIVE_PATTERNS = [
    r"\b(love|loved|great|excellent|amazing|fantastic|wonderful|best|perfect|outstanding|superb|awesome)\b",
    r"\b(fresh|delicious|tasty|yummy|good|nice|recommend|highly recommend|must visit|must try)\b",
    r"\b(friendly|helpful|quick|clean|cozy|comfortable|beautiful|ambiance|atmosphere|polite|courteous|hygienic)\b|\bfast\b(?!\s*food\b)",
    r"\b(worth it|value for money|affordable|reasonable|good price|reliable|timely|responsive|professional)\b",
    r"\b(will (come|visit|return|be back)|coming back|regular customer|loyal)\b",
]

NEGATIVE_PATTERNS = [
    r"\b(bad|terrible|awful|horrible|worst|poor|disappointing|disappointed|disgusting|pathetic|mediocre)\b",
    r"\b(slow|rude|unfriendly|dirty|expensive|overpriced|overcharged|noisy|crowded|unresponsive)\b",
    r"\b(complaint|issue|problem|waiting|waited|long wait|had to wait|wait time|delay|delayed|defective)\b"
    r"|\b(?:arrived|delivered|delivery|came|got|ran|running|too|very|always|super|extremely)\s+late\b"
    r"|\blate\s+(?:delivery|order|orders|service|arrival)\b",
    r"\b(never (again|coming back|return)|avoid|not worth|waste)\b",
    r"\b(cold food|wrong order|missing|stale|small portion)\b",
]

PRICING_PATTERNS = [
    r"(?:rs\.?|inr|₹|usd|\$|€|£)\s*\d+(?:[,\.]\d+)*",
    r"\d+(?:[,\.]\d+)*\s*(?:rs\.?|inr|₹|usd|\$|€|£)",
    r"\b(?:price|cost|charge|fee|rate|tariff|rate)\s*(?:is|was|of|for)?\s*(?:rs\.?|₹|\$)?\s*\d+",
    r"\b(?:affordable|expensive|cheap|budget|premium|luxury|value)\b",
    r"\b(?:starting|from|upto|up to|as low as|as much as)\s*(?:rs\.?|₹|\$)?\s*\d+",
]

COMPETITOR_PATTERNS = [
    r"\b(?:compared to|vs\.?|versus|better than|worse than|unlike|similar to)\b",
    r"\b(?:competitor|rival|alternative|option|choice|nearby|nearby place)\b",
]

MARKET_TREND_PATTERNS = [
    r"\b(?:trend|trending|popular|growing|rise|rising|demand|surge|increase|decrease)\b",
    r"\b(?:industry|market|sector|segment|category|space)\b",
    r"\b(?:2024|2025|new|modern|emerging|latest|recent)\b",
]

_REVIEW_CHROME_MARKERS = (
    "found this helpful",
    "other people found this review helpful",
    "write a comment",
    "report copy",
    "[email protected]",
    "file a complaint",
    "submit a complaint",
)

_SUBSTANTIVE_FEEDBACK_RE = re.compile(
    r"\b(?:food|taste|flavor|momo|momos|coffee|tea|drink|dish|menu|portion|"
    r"quality|fresh|stale|cold|hot|spicy|salty|sweet|hygien\w*|dirty|hair|insect|"
    r"staff|waiter|service|rude|polite|friendly|slow|fast|delay\w*|wait\w*|late|"
    r"deliver\w*|order\w*|wrong|missing|refund|price|cost|overcharg\w*|expensiv\w*|"
    r"ambian\w*|atmospher\w*|clean|packing|packaging|product|tool\w*|precision|"
    r"bad|worst|poor|good|great|best|love|loved|awesome|delicious|tasty|terrible)\b",
    re.IGNORECASE,
)


def clean_review_chrome(text: str) -> str:
    """
    Strip scraped review-site widget chrome, complaint-portal prefixes,
    Cloudflare email placeholders, and glued card headers/footers.
    """
    if not text:
        return ""

    cleaned = re.sub(r"\s+", " ", text).strip()
    lower = cleaned.lower()
    had_chrome = any(m in lower for m in _REVIEW_CHROME_MARKERS)

    # Remove Cloudflare email obfuscation text
    cleaned = re.sub(r"\[email\s+protected\]", " ", cleaned, flags=re.IGNORECASE)

    # MouthShut / complaint cards glue headers ending with "Report Copy" before the review body.
    if re.search(r"\bReport\s+Copy\b", cleaned, flags=re.IGNORECASE):
        parts = re.split(r"\bReport\s+Copy\b", cleaned, flags=re.IGNORECASE)
        cleaned = parts[-1].strip()
        had_chrome = True

    # Strip remaining leading review widget text & reviewer header metadata
    cleaned = re.sub(
        r"^(?:Helpful\s+\d+\s+other people found this review helpful\s*|"
        r"\d+\s+other people found this review helpful\s*|"
        r"\d+\s+found this helpful\s*|"
        r"Found this helpful\??\s*|"
        r"Helpful\s+(?=Found this helpful|\d+\s+other|\d+\s+found|$)|"
        r"Helpful\s*$|"
        r"Write a comment\s*)+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()

    # Strip reviewer handle + city + date header if it remained after Report Copy / widget prefix
    if had_chrome:
        cleaned = re.sub(
            r"^(?:[A-Z]\s+)?[A-Za-z0-9_.*@-]+\s+from\s+[A-Za-z][A-Za-z\s,.-]{1,40}?\s+"
            r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()
        cleaned = re.sub(
            r"^(?:[A-Z]\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()
        # Strip trailing glued street address or next reviewer's avatar initial
        cleaned = re.sub(r"\s+Address:\s*.*$", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"(?<=[a-z]{2})\s+[A-Z]$", "", cleaned).strip()

    # Strip leading snippet truncation markers such as "Read more [...] "
    cleaned = re.sub(
        r"^(?:(?:Read|See|Show)\s+more\s*(?:\[\.\.\.\]|…|\.\.\.)?\s*|\[\.\.\.\]\s*)+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()

    return re.sub(r"\s+", " ", cleaned).strip()


def is_review_noise(text: str) -> bool:
    """
    Return True when text is review-site UI boilerplate, complaint-portal
    navigation/stats, reviewer byline-only metadata, or non-informative filing text.
    """
    if not text or len(text.strip()) < 15:
        return True

    lower = text.strip().lower()

    if any(
        phrase in lower
        for phrase in (
            "found this helpful",
            "other people found this review helpful",
            "was this review helpful",
            "file a complaint",
            "submit a complaint",
            "post a complaint",
            "lodge a complaint",
            "write a comment",
            "write a review",
            "add a review",
            "read all reviews",
        )
    ):
        return True

    if re.search(r"\b\d+\s+complaints?\b", lower) and (
        "rank #" in lower or "pvt ltd" in lower or "submit" in lower
    ):
        return True

    if re.search(r"\brank\s*#\s*\d+\b", lower):
        return True

    # Meta-only complaint filing line with no concrete defect/issue mentioned
    if (
        re.search(r"\b(?:registered|filed|lodged|raised)\s+(?:this\s+|a\s+|the\s+)?complaint\b", lower)
        and not _SUBSTANTIVE_FEEDBACK_RE.search(lower)
    ):
        return True

    # Author/location byline only (e.g. "J Joy123* from Delhi," or "M meghna rout from Kol")
    if (
        re.match(
            r"^(?:[A-Z]\s+)?[A-Za-z0-9_.*@-]+(?:\s+[A-Za-z0-9_.*@-]+){0,3}\s+from\s+[A-Za-z][A-Za-z\s,.-]{1,40}[,.]?$",
            text.strip(),
        )
        and not _SUBSTANTIVE_FEEDBACK_RE.search(lower)
    ):
        return True

    return False


@dataclass
class ExtractedClaim:
    claim_id: str
    claim: str
    evidence_category: str
    source_passage: str
    extraction_method: str  # rule_based | snippet_only
    confidence: float
    is_direct: bool = True


class EvidenceExtractor:
    """
    Extracts structured claims from fetched page content or snippets.
    Uses deterministic regex patterns – not ML.
    """

    def extract_from_text(
        self,
        text: str,
        source_category: str,
        is_fetched_page: bool = True,
    ) -> List[ExtractedClaim]:
        """
        Extract evidence claims from text.
        Returns empty list if text is too short or irrelevant.
        """
        if not text or len(text.strip()) < 30:
            return []

        # Split into sentences for analysis
        sentences = self._split_sentences(text)
        claims: List[ExtractedClaim] = []

        for sent in sentences:
            sent_cleaned = clean_review_chrome(sent)
            if len(sent_cleaned) < 15 or is_review_noise(sent_cleaned):
                continue

            category = self._classify_sentence(sent_cleaned)
            if category is None:
                continue

            confidence = self._compute_confidence(
                sent_cleaned, category, source_category, is_fetched_page
            )

            # Only extract if there's a signal above noise floor
            if confidence < 0.25:
                continue

            claims.append(ExtractedClaim(
                claim_id=str(uuid.uuid4()),
                claim=self._normalize_claim(sent_cleaned),
                evidence_category=category,
                source_passage=sent_cleaned,
                extraction_method="rule_based" if is_fetched_page else "snippet_only",
                confidence=confidence,
                is_direct=True,
            ))

        # Cap per-source to avoid noise flooding
        return claims[:20]

    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences, bullet/pipe segments, and review-card boundaries."""
        # Split on sentence punctuation followed by whitespace, newlines, bullet/pipe delimiters,
        # or inline review-card UI separators when scraped snippets flatten multiple cards.
        chunks = re.split(
            r"(?<=[.!?])\s+|\n+|(?:\s+\|\s+|\s*•\s*)|"
            r"(?=\b(?:Helpful\s+(?:Found\s+this\s+helpful|\d+\s+other\s+people)|Write\s+a\s+comment\s+Report\s+Copy|File\s+a\s+Complaint)\b)",
            text,
            flags=re.IGNORECASE,
        )
        return [s.strip() for s in chunks if s and s.strip()]

    def _classify_sentence(self, sentence: str) -> Optional[str]:
        """Return the most likely evidence category for a sentence, or None."""
        lower = sentence.lower()

        pos_score = sum(1 for p in POSITIVE_PATTERNS if re.search(p, lower))
        neg_score = sum(1 for p in NEGATIVE_PATTERNS if re.search(p, lower))

        # Let clear praise/complaints (e.g. "great coffee for Rs. 200" or "overpriced & slow")
        # surface as customer voice instead of being hidden by pricing-only rules.
        if pos_score > 0 and neg_score == 0:
            return "customer_preference"
        if neg_score > 0 and pos_score == 0:
            return "customer_complaint"
        if pos_score > 0 and neg_score > 0:
            return "customer_experience"

        for p in PRICING_PATTERNS:
            if re.search(p, lower):
                return "pricing"

        # Market trends
        for p in MARKET_TREND_PATTERNS:
            if re.search(p, lower):
                return "market_trend"

        return None

    def _compute_confidence(
        self,
        sentence: str,
        category: str,
        source_category: str,
        is_fetched_page: bool,
    ) -> float:
        """
        Confidence reflects:
        1. Whether this is a fetched page or a snippet
        2. Whether the source is appropriate for the category
        3. Signal strength (number of matching patterns)
        """
        base = 0.5 if is_fetched_page else 0.3

        # Boost for appropriate source-category combinations
        if category in ("customer_preference", "customer_complaint", "customer_experience"):
            if source_category == "review_platform":
                base += 0.2
            elif source_category == "community_forum":
                base += 0.1
            elif source_category in ("official_website", "news"):
                base -= 0.2  # These are NOT customer voice

        if category == "pricing":
            base += 0.1  # Pricing patterns are fairly precise

        # Penalize very short sentences, but keep real review_platform/forum snippets extractable
        if len(sentence) < 40:
            base -= 0.1
            if not is_fetched_page and source_category in ("review_platform", "community_forum", "social_platform"):
                base = max(base, 0.28)

        return round(min(max(base, 0.0), 1.0), 3)

    def _normalize_claim(self, text: str) -> str:
        """Normalize whitespace and truncate to reasonable length."""
        text = re.sub(r"\s+", " ", text).strip()
        return text[:500]
