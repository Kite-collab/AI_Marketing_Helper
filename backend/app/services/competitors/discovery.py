"""
Competitor discovery and relevance scoring service.
Conservative approach – confirms competitors only with multiple signals.
"""
from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import List, Optional

from app.schemas.business import BusinessDNA

logger = logging.getLogger(__name__)

# Reject these as competitor names (generic phrases, addresses, landmarks, UI text)
REJECT_PATTERNS = [
    r"^\d+",                    # Starts with number
    r"^(the|a|an|this|that|our|your|their|my|all|some|any|no|new|more|best|top)\b",
    # Single generic category word
    r"^(menu|food|drinks?|cafe|coffee|restaurant|bar|bakery|shop|store)$",
    r"^\s*$",                   # Empty
    r"\b(article|post|review|reviews|list|best|top|guide|ranking|rating|ratings|overview)\b",
    r"\d{4}",                   # Years (article dates)
    r"^.{1,3}$",               # Too short
    r"^.{80,}$",               # Too long to be a business name
    # Addresses, roads, buildings, landmarks (common directory snippet false positives)
    r"\b(road|rd|street|st|lane|ln|avenue|ave|nagar|colony|sector|phase|block|floor|plot|shop|flat|room|building|bldg|tower|complex|plaza|mall|park|estate|commercial|industrial estate|industrial park|industrial area|square|chowk|marg|highway|bypass|near|opp|opposite|behind|beside|no)\b",
    # Non-competitor institutions, geo names, UI/action words
    r"\b(school|college|university|hospital|clinic|temple|church|mosque|station|airport|bank|atm|govt|government|police|court|ordered|order|save|delivery|hours|open|closed|contact|about|home|login|sign|register|privacy|terms|cookie|copyright|click|here|photos|directions)\b",
    r"\b(india|maharashtra|karnataka|gujarat|delhi|mumbai|pune|bangalore|bengaluru|chennai|hyderabad|kolkata)\b",
]

# Business entity signals (consumer + B2B/industrial)
BUSINESS_SIGNALS = [
    r"\b(cafe|coffee|roasters?|espresso|tea|chai|restaurant|bakery|bistro|kitchen|eatery|brewery)\b",
    r"\b(shop|store|salon|studio|gym|fitness|spa|bar)\b",
    r"\b(ltd|pvt|inc|llc|llp|co\.?|corp|industries|engineering|automation|tooling|dies|castings?|solutions|technologies|systems|works|enterprises|associates)\b",
    r"\b(established|founded|since|opened)\b",
    r"\b(located|address|visit us|find us)\b",
]


@dataclass
class CompetitorCandidate:
    competitor_id: str
    run_id: str
    canonical_name: str
    aliases: List[str] = field(default_factory=list)
    location: Optional[str] = None
    industry: Optional[str] = None
    offerings: List[str] = field(default_factory=list)
    confirmation_status: str = "plausible"  # confirmed | plausible | rejected
    relevance_score: float = 0.0
    score_breakdown: dict = field(default_factory=dict)
    evidence_references: List[str] = field(default_factory=list)
    description: Optional[str] = None


class CompetitorDiscoveryService:
    """
    Conservative competitor discovery:
    - Extracts candidate entities from relevant sources
    - Validates they are real businesses (not article titles, menu items, etc.)
    - Scores geographic + industry + offering similarity
    - Only confirms competitors with combined evidence strength >= threshold
    """

    CONFIRM_THRESHOLD = 0.65
    PLAUSIBLE_THRESHOLD = 0.35

    def discover(
        self,
        run_id: str,
        dna: BusinessDNA,
        sources: List[dict],
        evidence_list: List[dict],
    ) -> List[CompetitorCandidate]:
        """
        Main entry point.
        Returns a list of scored CompetitorCandidate objects.
        """
        candidates: dict[str, CompetitorCandidate] = {}  # canonical_name → candidate

        for source in sources:
            if source.get("query_category") != "competitor_discovery":
                continue

            text = (source.get("fetched_content") or source.get("snippet") or "")
            if not text:
                continue

            names = self._extract_candidate_names(text, dna)
            source_id = source.get("source_id") or source.get("id") or source.get("url") or ""

            for name in names:
                canonical = self._canonicalize_name(name)
                if not canonical or self._is_subject_business(canonical, dna.name):
                    continue
                if canonical in candidates:
                    # Add alias and evidence reference
                    if name not in candidates[canonical].aliases:
                        candidates[canonical].aliases.append(name)
                    if source_id and source_id not in candidates[canonical].evidence_references:
                        candidates[canonical].evidence_references.append(source_id)
                else:
                    candidate = CompetitorCandidate(
                        competitor_id=str(uuid.uuid4()),
                        run_id=run_id,
                        canonical_name=canonical,
                        aliases=[name],
                        location=self._extract_location(text, dna.location),
                        industry=dna.industry,
                        evidence_references=[source_id] if source_id else [],
                    )
                    candidates[canonical] = candidate

        # Score all candidates
        known_lower = [
            k.strip().lower()
            for k in (dna.known_competitors or "").split(",")
            if k.strip()
        ]
        scored: List[CompetitorCandidate] = []
        for candidate in candidates.values():
            # Skip if same as the subject business
            if self._is_subject_business(candidate.canonical_name, dna.name):
                continue

            score, breakdown = self._score_candidate(candidate, dna, sources)
            candidate.relevance_score = score
            candidate.score_breakdown = breakdown

            is_known = any(
                k in candidate.canonical_name.lower() or candidate.canonical_name.lower() in k
                for k in known_lower
            )
            has_multi_source = len(candidate.evidence_references) >= 2

            if score >= self.CONFIRM_THRESHOLD and (has_multi_source or is_known):
                candidate.confirmation_status = "confirmed"
            elif score >= self.PLAUSIBLE_THRESHOLD:
                candidate.confirmation_status = "plausible"
            else:
                candidate.confirmation_status = "rejected"

            scored.append(candidate)

        # Filter out rejected
        result = [c for c in scored if c.confirmation_status != "rejected"]
        result.sort(
            key=lambda x: (1 if x.confirmation_status == "confirmed" else 0, x.relevance_score),
            reverse=True,
        )

        logger.info(
            "CompetitorDiscovery: %d candidates → %d confirmed, %d plausible",
            len(scored),
            sum(1 for c in result if c.confirmation_status == "confirmed"),
            sum(1 for c in result if c.confirmation_status == "plausible"),
        )
        return result[:20]  # Cap at 20

    def _extract_candidate_names(self, text: str, dna: BusinessDNA) -> List[str]:
        """Extract potential business names from text using pattern matching."""
        names: List[str] = []

        # 1. Extract explicitly known competitors if mentioned in text
        if dna.known_competitors:
            for comp in dna.known_competitors.split(","):
                comp_clean = comp.strip()
                if comp_clean and comp_clean.lower() in text.lower():
                    names.append(comp_clean)

        # 2. Extract numbered/bulleted list entries (e.g. "1. Blue Tokai Coffee Roasters - ...")
        list_pattern = r"(?:^|\n)\s*(?:\d{1,2}[\.\)]|[-•*])\s+([A-Z][A-Za-z0-9&']+(?:\s+[A-Z][A-Za-z0-9&']+){1,4})(?=\s*(?:[-–—:|,\n]|$))"
        for match in re.findall(list_pattern, text):
            match = match.strip()
            if self._is_valid_candidate(match):
                names.append(match)

        # 3. Named entity heuristic: Title Case words (2-4 words)
        title_case_pattern = r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b"
        for match in re.findall(title_case_pattern, text):
            match = match.strip()
            if self._is_valid_candidate(match):
                names.append(match)

        # 4. Context patterns ("at X", "visiting X", "compared to X")
        context_pattern = r"(?:at|visiting|tried|compared to|vs\.?|versus)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})"
        for match in re.findall(context_pattern, text):
            match = match.strip()
            if self._is_valid_candidate(match):
                names.append(match)

        # Deduplicate
        return list(dict.fromkeys(names))[:10]  # Max 10 per source

    def _is_valid_candidate(self, name: str) -> bool:
        """Validate that a name could be a business entity."""
        for pattern in REJECT_PATTERNS:
            if re.search(pattern, name, re.IGNORECASE):
                return False

        # Require at least one business signal word, OR multiple title-case words
        word_count = len(name.split())
        has_signal = any(re.search(p, name, re.IGNORECASE) for p in BUSINESS_SIGNALS)
        return has_signal or word_count >= 2

    def _canonicalize_name(self, name: str) -> str:
        """Normalize name for deduplication."""
        # Remove common suffixes
        name = re.sub(r"\s+(cafe|restaurant|bakery|shop|store|the|a)\s*$", "", name, flags=re.IGNORECASE)
        return name.strip().title()

    def _is_subject_business(self, candidate_name: str, business_name: str) -> bool:
        """Check if the candidate is the same as the subject business."""
        cn = candidate_name.lower().strip()
        bn = business_name.lower().strip()
        return cn == bn or bn in cn or cn in bn

    def _extract_location(self, text: str, business_location: str) -> Optional[str]:
        """Try to extract a location hint from text."""
        location_lower = business_location.lower()
        if location_lower in text.lower():
            return business_location
        return None

    def _score_candidate(
        self,
        candidate: CompetitorCandidate,
        dna: BusinessDNA,
        sources: List[dict],
    ) -> tuple[float, dict]:
        """
        Score a competitor candidate on multiple dimensions.
        Returns (score, breakdown).
        """
        # ── Geographic relevance ───────────────────────────────────────────────
        geo_score = 0.0
        if candidate.location:
            loc_lower = candidate.location.lower()
            if dna.location.lower() in loc_lower or loc_lower in dna.location.lower():
                geo_score = 1.0
            elif any(part in loc_lower for part in dna.location.lower().split()):
                geo_score = 0.5
        else:
            # Location unknown – assign partial score
            geo_score = 0.3

        # ── Industry similarity ────────────────────────────────────────────────
        all_names_text = " ".join([candidate.canonical_name, *candidate.aliases]).lower()
        industry_tokens = {
            tok.strip(".,/").lower()
            for tok in f"{dna.industry} {dna.products_services}".replace("/", " ").replace(",", " ").split()
            if len(tok.strip(".,/")) >= 3
        }
        has_biz_signal = any(re.search(p, all_names_text, re.IGNORECASE) for p in BUSINESS_SIGNALS)
        has_industry_token = any(tok in all_names_text for tok in industry_tokens)
        is_known = bool(dna.known_competitors) and any(
            k.strip().lower() in all_names_text
            for k in dna.known_competitors.split(",")
            if k.strip()
        )
        if is_known:
            industry_score = 1.0
        elif has_industry_token or has_biz_signal:
            industry_score = 0.85
        else:
            industry_score = 0.35

        # ── Evidence count (independent appearances) ───────────────────────────
        evidence_score = min(len(candidate.evidence_references) / 3.0, 1.0)

        # ── Name quality (not generic) ─────────────────────────────────────────
        name_score = 0.8 if has_biz_signal else (0.55 if len(candidate.canonical_name.split()) >= 2 else 0.35)

        # ── Combined ───────────────────────────────────────────────────────────
        total = (
            0.35 * geo_score +
            0.25 * industry_score +
            0.25 * evidence_score +
            0.15 * name_score
        )

        breakdown = {
            "geographic_relevance": round(geo_score, 2),
            "industry_similarity": round(industry_score, 2),
            "evidence_count_score": round(evidence_score, 2),
            "name_quality": round(name_score, 2),
            "total": round(total, 3),
        }

        return round(total, 3), breakdown
