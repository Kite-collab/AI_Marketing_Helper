"""
Customer Intelligence service.
Analyzes customer-voice evidence to produce structured intelligence.
Only uses review_platform, community_forum, social_platform sources.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, List, Optional

from app.services.evidence.extractor import clean_review_chrome, is_review_noise

logger = logging.getLogger(__name__)

CUSTOMER_VOICE_CATEGORIES = {"review_platform", "community_forum", "social_platform"}

_SUBURB_TO_CITY = {
    "kothrud": "pune", "viman nagar": "pune", "baner": "pune", "wakad": "pune",
    "hinjewadi": "pune", "hadapsar": "pune", "koregaon park": "pune",
    "karve nagar": "pune", "pimpri": "pune", "chinchwad": "pune",
    "bandra": "mumbai", "andheri": "mumbai", "powai": "mumbai", "dadar": "mumbai",
    "juhu": "mumbai", "thane": "mumbai", "navi mumbai": "mumbai",
    "koramangala": "bangalore", "indiranagar": "bangalore", "whitefield": "bangalore",
    "jayanagar": "bangalore", "hsr": "bangalore",
    "connaught place": "delhi", "hauz khas": "delhi", "saket": "delhi",
    "gurgaon": "delhi", "gurugram": "delhi", "noida": "delhi",
    "garia": "kolkata", "salt lake": "kolkata", "park street": "kolkata",
    "adyar": "chennai", "anna nagar": "chennai", "t nagar": "chennai",
    "banjara hills": "hyderabad", "jubilee hills": "hyderabad", "madhapur": "hyderabad",
}

_CITY_ALIASES = {
    "new delhi": "delhi",
    "calcutta": "kolkata",
    "bombay": "mumbai",
    "bengaluru": "bangalore",
}

_EXPLICIT_BRANCH_CITY_RE = re.compile(
    r"(?:"
    r"(?:\bfrom|\bbranch[, ]+|\bin|\bat|\boutlets?\s+(?:in|at))\s+"
    r"(?P<city1>kolkata|calcutta|delhi|new delhi|mumbai|bombay|bangalore|bengaluru|"
    r"chennai|hyderabad|ahmedabad|jaipur|lucknow|chandigarh|surat|kochi|nagpur|"
    r"indore|bhopal|patna|guwahati|pune|london|new york|chicago|austin)"
    r"|\b(?P<city2>kolkata|calcutta|delhi|new delhi|mumbai|bombay|bangalore|bengaluru|"
    r"chennai|hyderabad|ahmedabad|jaipur|lucknow|chandigarh|surat|kochi|nagpur|"
    r"indore|bhopal|patna|guwahati|pune|london|new york|chicago|austin)\s+branch"
    r")\b",
    re.IGNORECASE,
)

ASPECT_KEYWORDS = {
    "product_quality": ["food", "quality", "fresh", "stale", "taste", "flavor", "menu", "item", "dish", "product", "precision", "finish", "tolerance", "material", "casting", "tooling"],
    "service": ["staff", "service", "waiter", "team", "help", "helpful", "rude", "friendly", "attentive", "support", "response", "communication", "engineer"],
    "pricing_value": ["price", "cost", "expensive", "cheap", "affordable", "value", "worth", "money", "quote", "pricing", "₹", "$"],
    "ambience": ["ambiance", "atmosphere", "vibe", "noise", "music", "decor", "clean", "dirty", "cozy", "comfortable"],
    "convenience": ["location", "parking", "access", "delivery", "online", "order", "easy", "convenient", "website", "enquiry", "inquiry"],
    "wait_time": ["wait", "waiting", "slow", "quick", "fast", "time", "queue", "line", "turnaround", "lead time", "delay"],
}

RETAIL_NOISE_PATTERNS = (
    "shopping experience",
    "top-brand outlets",
    "top brand outlets",
    "food court",
    "mall ",
    "dine in",
    "waiter",
    "delicious food",
)


@dataclass
class CustomerIntelligence:
    run_id: str
    what_customers_like: List[str] = field(default_factory=list)
    what_customers_dislike: List[str] = field(default_factory=list)
    frequently_mentioned: List[str] = field(default_factory=list)
    customer_priorities: List[str] = field(default_factory=list)
    recurring_complaints: List[str] = field(default_factory=list)
    aspect_sentiments: List[dict] = field(default_factory=list)
    business_implications: List[str] = field(default_factory=list)
    evidence_count: int = 0
    confidence_label: str = "insufficient"


class CustomerIntelligenceService:
    """
    Builds structured customer intelligence from validated evidence.
    Only uses evidence from customer-voice sources.
    Does not invent complaints or preferences.
    """

    MIN_EVIDENCE_FOR_CONFIDENCE = 5

    def analyze(self, run_id: str, evidence_list: List[dict], dna: Optional[Any] = None) -> CustomerIntelligence:
        result = CustomerIntelligence(run_id=run_id)

        # ── Filter and clean customer-voice evidence only ──────────────────────
        customer_evidence: List[dict] = []
        for e in evidence_list:
            if (
                e.get("source_category") not in CUSTOMER_VOICE_CATEGORIES
                or e.get("validation_status") not in ("valid", "uncertain")
                or e.get("is_duplicate", False)
            ):
                continue

            cleaned_claim = clean_review_chrome(e.get("claim", ""))
            if not cleaned_claim or is_review_noise(cleaned_claim):
                continue
            if not self._is_relevant_to_business(cleaned_claim, dna):
                continue
            if self._is_location_mismatched(cleaned_claim, dna):
                continue

            customer_evidence.append(
                {**e, "claim": cleaned_claim} if cleaned_claim != e.get("claim", "") else e
            )

        result.evidence_count = len(customer_evidence)

        if not customer_evidence:
            result.confidence_label = "insufficient"
            return result

        # ── Separate positive and negative (include mixed customer_experience items too) ──
        positive = [e for e in customer_evidence if e.get("evidence_category") == "customer_preference"]
        negative = [e for e in customer_evidence if e.get("evidence_category") == "customer_complaint"]
        mixed = [e for e in customer_evidence if e.get("evidence_category") == "customer_experience"]

        # ── Extract top mentions from claims ───────────────────────────────────
        all_claims = [e.get("claim", "") for e in customer_evidence]

        result.what_customers_like = self._summarize_claims(positive or mixed)[:6]
        result.what_customers_dislike = self._summarize_claims(negative or mixed)[:6]
        result.frequently_mentioned = self._extract_frequent_aspects(all_claims)[:6]
        result.recurring_complaints = self._extract_recurring_complaints(negative)[:4]
        result.customer_priorities = self._infer_priorities(customer_evidence)[:5]

        # ── Aspect sentiments ──────────────────────────────────────────────────
        result.aspect_sentiments = self._compute_aspect_sentiments(customer_evidence)

        # ── Business implications ──────────────────────────────────────────────
        result.business_implications = self._generate_implications(
            result.what_customers_like,
            result.what_customers_dislike,
            result.aspect_sentiments,
        )

        # ── Confidence label ───────────────────────────────────────────────────
        if result.evidence_count >= self.MIN_EVIDENCE_FOR_CONFIDENCE:
            result.confidence_label = "moderate" if result.evidence_count < 15 else "high"
        else:
            result.confidence_label = "low"

        logger.info("CustomerIntelligence: %d evidence items → confidence=%s",
                    result.evidence_count, result.confidence_label)
        return result

    def _is_relevant_to_business(self, claim: str, dna: Optional[Any]) -> bool:
        """Filter obvious consumer-retail/mall noise when analyzing non-retail/B2B businesses."""
        if not dna or not claim:
            return True
        biz_context = f"{getattr(dna, 'industry', '')} {getattr(dna, 'products_services', '')}".lower()
        is_consumer_retail = any(
            kw in biz_context
            for kw in ("cafe", "coffee", "restaurant", "bakery", "food", "retail", "mall", "fashion", "boutique", "salon", "spa", "hotel")
        )
        if is_consumer_retail:
            return True
        claim_lower = claim.lower()
        biz_name = getattr(dna, "name", "").lower()
        if biz_name and biz_name in claim_lower:
            return True
        return not any(noise in claim_lower for noise in RETAIL_NOISE_PATTERNS)

    def _is_location_mismatched(self, claim: str, dna: Optional[Any]) -> bool:
        """Exclude claims explicitly tied to a different city's branch or reviewer city."""
        if not dna or not claim:
            return False
        target_loc = (getattr(dna, "location", "") or "").lower().strip()
        if not target_loc:
            return False

        # Resolve expected city names (including parent city for known suburbs like Kothrud -> Pune)
        allowed_cities: set[str] = set()
        for word in re.findall(r"[a-z]+(?:\s+[a-z]+)?", target_loc):
            canonical = _CITY_ALIASES.get(word, word)
            allowed_cities.add(canonical)
            if word in _SUBURB_TO_CITY:
                allowed_cities.add(_SUBURB_TO_CITY[word])
        for suburb, parent_city in _SUBURB_TO_CITY.items():
            if suburb in target_loc:
                allowed_cities.add(parent_city)

        for m in _EXPLICIT_BRANCH_CITY_RE.finditer(claim):
            raw_city = (m.group("city1") or m.group("city2") or "").lower().strip()
            canonical_city = _CITY_ALIASES.get(raw_city, raw_city)
            if canonical_city and canonical_city not in allowed_cities and canonical_city not in target_loc:
                return True
        return False

    def _summarize_claims(self, evidence_list: List[dict]) -> List[str]:
        """Return deduplicated short summaries of claims."""
        seen: set[str] = set()
        summaries = []
        for e in evidence_list:
            claim = e.get("claim", "").strip()
            if not claim:
                continue
            short = claim[:120]
            key = short.lower()[:60]
            if key not in seen:
                seen.add(key)
                summaries.append(short)
        return summaries

    def _extract_frequent_aspects(self, claims: List[str]) -> List[str]:
        """Find the most frequently mentioned aspects across all claims."""
        aspect_counts = Counter()
        for claim in claims:
            lower = claim.lower()
            for aspect, keywords in ASPECT_KEYWORDS.items():
                if any(kw in lower for kw in keywords):
                    aspect_counts[aspect] += 1
        return [a.replace("_", " ").title() for a, _ in aspect_counts.most_common(6)]

    def _extract_recurring_complaints(self, negative_evidence: List[dict]) -> List[str]:
        """Extract complaints that appear in multiple evidence items."""
        if len(negative_evidence) < 2:
            return []
        return self._summarize_claims(negative_evidence[:4])

    def _infer_priorities(self, evidence_list: List[dict]) -> List[str]:
        """Infer what customers seem to prioritize based on mention frequency."""
        aspects = self._extract_frequent_aspects([e.get("claim", "") for e in evidence_list])
        return aspects[:5]

    def _compute_aspect_sentiments(self, evidence_list: List[dict]) -> List[dict]:
        """Compute per-aspect sentiment with evidence references."""
        aspect_data: dict[str, dict] = {}

        for ev in evidence_list:
            claim_lower = ev.get("claim", "").lower()
            cat = ev.get("evidence_category", "")
            ev_id = ev.get("id", ev.get("claim_id", ""))

            for aspect, keywords in ASPECT_KEYWORDS.items():
                if any(kw in claim_lower for kw in keywords):
                    if aspect not in aspect_data:
                        aspect_data[aspect] = {
                            "positive": 0, "negative": 0,
                            "evidence_ids": [],
                        }
                    if cat == "customer_preference":
                        aspect_data[aspect]["positive"] += 1
                    elif cat == "customer_complaint":
                        aspect_data[aspect]["negative"] += 1
                    elif cat == "customer_experience":
                        aspect_data[aspect]["positive"] += 1
                        aspect_data[aspect]["negative"] += 1
                    aspect_data[aspect]["evidence_ids"].append(ev_id)

        results = []
        for aspect, data in aspect_data.items():
            pos = data["positive"]
            neg = data["negative"]
            total = pos + neg

            if total == 0:
                continue
            elif pos > neg * 2:
                sentiment = "positive"
            elif neg > pos * 2:
                sentiment = "negative"
            elif pos > 0 and neg > 0:
                sentiment = "mixed"
            else:
                sentiment = "neutral"

            summary = self._aspect_summary(aspect, sentiment, pos, neg)

            results.append({
                "aspect": aspect.replace("_", " ").title(),
                "sentiment": sentiment,
                "mentions": total,
                "summary": summary,
                "evidence_ids": data["evidence_ids"][:10],
            })

        return sorted(results, key=lambda x: x["mentions"], reverse=True)

    def _aspect_summary(self, aspect: str, sentiment: str, pos: int, neg: int) -> str:
        aspect_label = aspect.replace("_", " ")
        if sentiment == "positive":
            return f"Customers generally have positive things to say about {aspect_label}."
        elif sentiment == "negative":
            return f"Customers have raised concerns about {aspect_label}."
        elif sentiment == "mixed":
            return f"Customers have mixed feelings about {aspect_label} ({pos} positive, {neg} negative mentions)."
        return f"{aspect_label.title()} was mentioned in reviews."

    def _generate_implications(
        self, likes: List[str], dislikes: List[str], aspect_sentiments: List[dict]
    ) -> List[str]:
        """Generate business-facing implications from patterns. Does not invent advice."""
        implications = []
        negative_aspects = [a["aspect"] for a in aspect_sentiments if a["sentiment"] == "negative"]
        positive_aspects = [a["aspect"] for a in aspect_sentiments if a["sentiment"] == "positive"]

        if positive_aspects:
            implications.append(
                f"Customers consistently praise: {', '.join(positive_aspects[:3])}. "
                "These are areas of strength worth preserving and promoting."
            )
        if negative_aspects:
            implications.append(
                f"Customer concerns cluster around: {', '.join(negative_aspects[:3])}. "
                "Addressing these could improve satisfaction and retention."
            )
        if not implications:
            implications.append(
                "Insufficient customer evidence to generate business-specific implications. "
                "Gathering more reviews would improve this analysis."
            )
        return implications
