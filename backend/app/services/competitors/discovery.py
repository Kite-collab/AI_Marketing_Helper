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

# Reject these as competitor names (generic phrases, not businesses)
REJECT_PATTERNS = [
    r"^\d+",                    # Starts with number
    r"^(the|a|an|this|that)\b", # Generic articles
    # Only reject if the ENTIRE name is a single generic category word (no other words)
    r"^(menu|food|drinks?|cafe|coffee|restaurant|bar|bakery|shop|store)$",
    r"^\s*$",                   # Empty
    r"\b(article|post|review|list|best|top|guide)\b",   # Article titles
    r"\d{4}",                   # Years (article dates)
    r"^.{1,3}$",               # Too short
    r"^.{80,}$",               # Too long to be a business name
]

# Business entity signals
BUSINESS_SIGNALS = [
    r"\b(cafe|restaurant|bakery|shop|store|salon|studio|gym|fitness|spa|bar|bistro)\b",
    r"\b(ltd|pvt|inc|llc|co\.?)\b",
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
            source_id = source.get("id", "")

            for name in names:
                canonical = self._canonicalize_name(name)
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
        scored: List[CompetitorCandidate] = []
        for candidate in candidates.values():
            # Skip if same as the subject business
            if self._is_subject_business(candidate.canonical_name, dna.name):
                continue

            score, breakdown = self._score_candidate(candidate, dna, sources)
            candidate.relevance_score = score
            candidate.score_breakdown = breakdown

            if score >= self.CONFIRM_THRESHOLD:
                candidate.confirmation_status = "confirmed"
            elif score >= self.PLAUSIBLE_THRESHOLD:
                candidate.confirmation_status = "plausible"
            else:
                candidate.confirmation_status = "rejected"

            scored.append(candidate)

        # Filter out rejected
        result = [c for c in scored if c.confirmation_status != "rejected"]
        result.sort(key=lambda x: x.relevance_score, reverse=True)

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

        # Named entity heuristic: Title Case words not at sentence start
        # Look for sequences of 2-4 Title Case words
        title_case_pattern = r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b"
        matches = re.findall(title_case_pattern, text)

        for match in matches:
            match = match.strip()
            if self._is_valid_candidate(match):
                names.append(match)

        # Also extract names from "at X", "visiting X", "tried X" patterns
        context_pattern = r"(?:at|visiting|tried|from|called|named)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})"
        ctx_matches = re.findall(context_pattern, text)
        for match in ctx_matches:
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
        industry_score = 0.8  # Same industry (all came from industry queries)

        # ── Evidence count (independent appearances) ───────────────────────────
        evidence_score = min(len(candidate.evidence_references) / 3.0, 1.0)

        # ── Name quality (not generic) ─────────────────────────────────────────
        name_score = 0.7 if len(candidate.canonical_name.split()) >= 2 else 0.4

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
