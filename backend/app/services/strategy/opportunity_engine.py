"""
Market Opportunity Detection Engine.
Generates opportunities from fused evidence using transparent, configurable rules.
Does NOT generate opportunities without evidence support.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import List, Optional

from app.schemas.business import BusinessDNA

logger = logging.getLogger(__name__)


@dataclass
class MarketOpportunity:
    opportunity_id: str
    run_id: str
    title: str
    category: str
    explanation: str
    detection_reason: str
    confidence_label: str  # high | medium | low | insufficient
    limitations: str
    suggested_actions: List[str] = field(default_factory=list)
    supporting_evidence_ids: List[str] = field(default_factory=list)


class OpportunityEngine:
    """
    Detects market opportunities using rule-based pattern matching on evidence.
    Rules are transparent and configurable.
    """

    MIN_EVIDENCE_STRENGTH = 2  # Min non-duplicate evidence items needed

    def detect(
        self,
        run_id: str,
        dna: BusinessDNA,
        customer_intelligence: dict,
        competitors: List[dict],
        evidence_list: List[dict],
        patterns: List[dict],
    ) -> List[MarketOpportunity]:
        """Detect market opportunities from structured evidence."""
        opportunities: List[MarketOpportunity] = []

        # ── Rule 1: Service gap (documented complaints, limited competitor differentiation) ──
        opp = self._detect_service_gap(run_id, dna, customer_intelligence, evidence_list)
        if opp:
            opportunities.append(opp)

        # ── Rule 2: Pricing opportunity (pricing mentions + customer dissatisfaction) ────
        opp = self._detect_pricing_opportunity(run_id, dna, evidence_list, customer_intelligence)
        if opp:
            opportunities.append(opp)

        # ── Rule 3: Competitive gap (confirmed competitors but uncovered preferences) ──────
        opp = self._detect_competitive_gap(run_id, dna, competitors, customer_intelligence, evidence_list)
        if opp:
            opportunities.append(opp)

        # ── Rule 4: Industry demand & digital growth opportunity ───────────────────────
        opp = self._detect_market_trend_opportunity(run_id, dna, evidence_list)
        if opp:
            opportunities.append(opp)

        logger.info("OpportunityEngine: %d opportunities for run %s", len(opportunities), run_id)
        return opportunities

    def _detect_service_gap(
        self,
        run_id: str,
        dna: BusinessDNA,
        ci: dict,
        evidence_list: List[dict],
    ) -> Optional[MarketOpportunity]:
        """Only trigger if documented complaints exist with sufficient independent evidence."""
        neg_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") == "customer_complaint"
            and not e.get("is_duplicate", False)
            and e.get("validation_status") in ("valid", "uncertain")
        ]

        if len(neg_evidence) < self.MIN_EVIDENCE_STRENGTH:
            return None

        neg_aspects = [
            a for a in ci.get("aspect_sentiments", [])
            if a.get("sentiment") == "negative"
        ]
        if not neg_aspects:
            return None

        aspect_labels = [a["aspect"] for a in neg_aspects[:2]]

        return MarketOpportunity(
            opportunity_id=str(uuid.uuid4()),
            run_id=run_id,
            title=f"Service Quality Improvement in {aspect_labels[0] if aspect_labels else 'Key Areas'}",
            category="customer_experience",
            explanation=(
                f"Evidence indicates customer dissatisfaction with {', '.join(aspect_labels)}. "
                "Businesses that address these pain points may improve retention and word-of-mouth."
            ),
            detection_reason=(
                f"Detected {len(neg_evidence)} independent customer complaints focusing on "
                f"{', '.join(aspect_labels)}."
            ),
            confidence_label="medium" if len(neg_evidence) >= 5 else "low",
            limitations=(
                "Opportunity is based on online reviews which may over-represent unhappy customers. "
                "Internal customer surveys would provide stronger evidence."
            ),
            suggested_actions=[
                f"Survey existing customers about {aspect_labels[0] if aspect_labels else 'service quality'}",
                "Implement a systematic feedback collection process",
                "Define measurable improvement targets",
            ],
            supporting_evidence_ids=[e.get("id", "") for e in neg_evidence[:8]],
        )

    def _detect_pricing_opportunity(
        self,
        run_id: str,
        dna: BusinessDNA,
        evidence_list: List[dict],
        ci: dict,
    ) -> Optional[MarketOpportunity]:
        """Only trigger if pricing evidence exists AND customer sentiment on pricing is negative."""
        pricing_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") == "pricing"
            and not e.get("is_duplicate", False)
        ]
        if len(pricing_evidence) < self.MIN_EVIDENCE_STRENGTH:
            return None

        price_aspects = [
            a for a in ci.get("aspect_sentiments", [])
            if "price" in a.get("aspect", "").lower() or "value" in a.get("aspect", "").lower()
        ]
        if not price_aspects:
            return None

        sentiment = price_aspects[0].get("sentiment", "mixed")
        if sentiment == "positive":
            return None  # Positive pricing perception is NOT a gap

        return MarketOpportunity(
            opportunity_id=str(uuid.uuid4()),
            run_id=run_id,
            title="Pricing and Value Communication Opportunity",
            category="pricing",
            explanation=(
                f"Pricing perception in the market is {sentiment}. "
                "There may be an opportunity to better communicate value or review price positioning."
            ),
            detection_reason=(
                f"Found {len(pricing_evidence)} pricing observations with {sentiment} customer sentiment."
            ),
            confidence_label="low",
            limitations=(
                "Pricing data from public sources may be incomplete. "
                "Do not change pricing strategy without direct customer feedback."
            ),
            suggested_actions=[
                "Gather customer feedback specifically about price-value perception",
                "Benchmark prices against top 3 competitors",
                "Test value communication messaging",
            ],
            supporting_evidence_ids=[e.get("id", "") for e in pricing_evidence[:6]],
        )

    def _detect_competitive_gap(
        self,
        run_id: str,
        dna: BusinessDNA,
        competitors: List[dict],
        ci: dict,
        evidence_list: List[dict],
    ) -> Optional[MarketOpportunity]:
        """Only trigger if confirmed competitors exist AND business has documented strengths."""
        confirmed = [c for c in competitors if c.get("confirmation_status") == "confirmed"]
        if not confirmed:
            return None

        strengths = ci.get("what_customers_like", [])
        if not strengths:
            return None

        pos_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") == "customer_preference"
            and not e.get("is_duplicate", False)
        ]
        if len(pos_evidence) < self.MIN_EVIDENCE_STRENGTH:
            return None

        competitor_names = [c.get("canonical_name", "") for c in confirmed[:2]]

        return MarketOpportunity(
            opportunity_id=str(uuid.uuid4()),
            run_id=run_id,
            title="Leverage Documented Strengths Against Competitors",
            category="differentiation",
            explanation=(
                f"Your market has {len(confirmed)} confirmed competitors including "
                f"{', '.join(competitor_names)}. "
                f"Customers already highlight: {strengths[0][:100] if strengths else 'specific strengths'}. "
                "Actively promoting what you already do well can create clearer differentiation."
            ),
            detection_reason=(
                f"Found {len(confirmed)} confirmed competitors and {len(pos_evidence)} "
                "independent positive customer observations."
            ),
            confidence_label="medium" if len(pos_evidence) >= 5 else "low",
            limitations=(
                "Competitor information is based on publicly available data only. "
                "Market dynamics may change."
            ),
            suggested_actions=[
                f"Create marketing content around: {strengths[0][:80] if strengths else 'your strengths'}",
                "Develop a clear differentiation statement",
                f"Monitor what {competitor_names[0] if competitor_names else 'competitors'} promote",
            ],
            supporting_evidence_ids=[e.get("id", "") for e in pos_evidence[:6]],
        )

    def _detect_market_trend_opportunity(
        self,
        run_id: str,
        dna: BusinessDNA,
        evidence_list: List[dict],
    ) -> Optional[MarketOpportunity]:
        """Detect growth opportunities from market trend and competitor evidence."""
        trend_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") in ("market_trend", "competitor")
            and not e.get("is_duplicate", False)
            and e.get("validation_status") in ("valid", "uncertain")
        ]
        if len(trend_evidence) < self.MIN_EVIDENCE_STRENGTH:
            return None

        top_offering = dna.products_services.split(",")[0].strip()
        return MarketOpportunity(
            opportunity_id=str(uuid.uuid4()),
            run_id=run_id,
            title=f"Capture More Enquiries for {top_offering or dna.industry}",
            category="channels",
            explanation=(
                f"Active market demand and competitor listings exist around {dna.industry} in your region. "
                f"Making it easy for {dna.target_customer} to find {dna.name} and request a quote or enquiry online "
                f"supports your goal to {dna.primary_goal.lower()}."
            ),
            detection_reason=f"Found {len(trend_evidence)} market trend and competitor signals in your sector.",
            confidence_label="medium" if len(trend_evidence) >= 5 else "low",
            limitations="Based on public web pages and directories; actual enquiry conversion depends on follow-up and pricing.",
            suggested_actions=[
                f"Highlight {top_offering or dna.products_services[:60]} clearly on your website and business listings",
                "Add a simple quote/enquiry form with clear response times",
            ],
            supporting_evidence_ids=[e.get("id", "") for e in trend_evidence[:6]],
        )
