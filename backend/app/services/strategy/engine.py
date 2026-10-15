"""
Deterministic Strategy Decision Engine.
The LLM is NOT the decision-maker here – it only explains validated recommendations.
Strategy rules are explicit, transparent, and testable.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import List, Optional

from app.core.config import settings
from app.schemas.business import BusinessDNA

logger = logging.getLogger(__name__)


@dataclass
class Recommendation:
    recommendation_id: str
    run_id: str
    category: str  # positioning | targeting | differentiation | pricing | customer_experience | channels
    title: str
    action: str
    rationale: str
    goal_alignment: str
    supporting_evidence_ids: List[str] = field(default_factory=list)
    marketing_theory_refs: List[str] = field(default_factory=list)
    assumptions: str = ""
    limitations: str = ""
    confidence_label: str = "low"  # high | medium | low
    validation_status: str = "pending"  # approved | needs_review | rejected
    validation_reasons: List[str] = field(default_factory=list)
    groq_explanation: Optional[str] = None


class StrategyEngine:
    """
    Deterministic strategy engine:
    - Each recommendation is generated only when its evidence conditions are met
    - Generic marketing advice is rejected if not supported by actual evidence
    - No recommendation is generated just because a category exists
    """

    def generate_recommendations(
        self,
        run_id: str,
        dna: BusinessDNA,
        customer_intelligence: dict,
        competitors: List[dict],
        evidence_list: List[dict],
        opportunities: List[dict],
        rag_contexts: dict,  # category → RAGContext
    ) -> List[Recommendation]:
        """Generate recommendations from structured evidence. Returns validated list."""
        recommendations: List[Recommendation] = []

        # ── Rule 1: Customer Experience Improvement ────────────────────────────
        rec = self._rule_customer_experience(run_id, dna, customer_intelligence, evidence_list)
        if rec:
            recommendations.append(rec)

        # ── Rule 2: Differentiation from Competitors ───────────────────────────
        rec = self._rule_differentiation(run_id, dna, competitors, customer_intelligence, evidence_list)
        if rec:
            recommendations.append(rec)

        # ── Rule 3: Pricing Positioning ────────────────────────────────────────
        rec = self._rule_pricing(run_id, dna, evidence_list, customer_intelligence)
        if rec:
            recommendations.append(rec)

        # ── Rule 4: Positioning Clarity ───────────────────────────────────────
        rec = self._rule_positioning(run_id, dna, customer_intelligence, evidence_list)
        if rec:
            recommendations.append(rec)

        # ── Rule 5: Opportunity-driven recommendation ──────────────────────────
        for opp in opportunities[:2]:
            rec = self._rule_from_opportunity(run_id, dna, opp, evidence_list)
            if rec:
                recommendations.append(rec)

        # ── Attach theory references ───────────────────────────────────────────
        for rec in recommendations:
            rag_ctx = rag_contexts.get(rec.category)
            if rag_ctx and hasattr(rag_ctx, "chunks"):
                refs = [
                    f"{c.document_name}, p.{c.page_number} (sim={c.similarity:.2f})"
                    for c in rag_ctx.chunks[:3]
                ]
                rec.marketing_theory_refs = refs

        logger.info("StrategyEngine: Generated %d recommendations for run %s",
                    len(recommendations), run_id)
        return recommendations

    # ── Individual rule implementations ───────────────────────────────────────

    def _rule_customer_experience(
        self,
        run_id: str,
        dna: BusinessDNA,
        ci: dict,
        evidence_list: List[dict],
    ) -> Optional[Recommendation]:
        """Generate only if there are documented customer complaints with sufficient evidence."""
        complaints = ci.get("what_customers_dislike", [])
        neg_aspects = [
            a for a in ci.get("aspect_sentiments", [])
            if a.get("sentiment") == "negative"
        ]

        if not complaints and not neg_aspects:
            return None

        neg_evidence_ids = [
            e.get("id", "") for e in evidence_list
            if e.get("evidence_category") == "customer_complaint"
            and e.get("validation_status") in ("valid", "uncertain")
        ]

        if len(neg_evidence_ids) < settings.min_evidence_for_recommendation:
            return None

        aspect_labels = [a["aspect"] for a in neg_aspects[:2]]
        complaint_sample = complaints[0] if complaints else "service issues"

        return Recommendation(
            recommendation_id=str(uuid.uuid4()),
            run_id=run_id,
            category="customer_experience",
            title="Address Key Customer Pain Points",
            action=(
                f"Investigate and address the issues most frequently raised by customers: "
                f"{', '.join(aspect_labels) if aspect_labels else 'service and product quality'}. "
                f"Start with: {complaint_sample[:100]}"
            ),
            rationale=(
                f"Analysis of {len(neg_evidence_ids)} customer complaints shows recurring concerns "
                f"about {', '.join(aspect_labels) if aspect_labels else 'service quality'}. "
                "Resolving documented pain points is directly correlated with retention."
            ),
            goal_alignment=f"Addresses '{dna.primary_goal}' by reducing friction in customer experience.",
            supporting_evidence_ids=neg_evidence_ids[:8],
            assumptions="Assumes customer reviews represent the broader customer base.",
            limitations=(
                "Based on online reviews which may over-represent extreme experiences. "
                "Direct customer interviews would provide stronger evidence."
            ),
            confidence_label="medium" if len(neg_evidence_ids) >= 5 else "low",
        )

    def _rule_differentiation(
        self,
        run_id: str,
        dna: BusinessDNA,
        competitors: List[dict],
        ci: dict,
        evidence_list: List[dict],
    ) -> Optional[Recommendation]:
        """Generate only if confirmed competitors exist and customer preferences are documented."""
        confirmed_competitors = [c for c in competitors if c.get("confirmation_status") == "confirmed"]
        if not confirmed_competitors:
            return None

        pos_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") == "customer_preference"
            and e.get("validation_status") in ("valid", "uncertain")
        ]
        if len(pos_evidence) < settings.min_evidence_for_recommendation:
            return None

        strengths = ci.get("what_customers_like", [])
        competitor_names = [c.get("canonical_name", "") for c in confirmed_competitors[:3]]

        return Recommendation(
            recommendation_id=str(uuid.uuid4()),
            run_id=run_id,
            category="differentiation",
            title="Amplify Documented Competitive Strengths",
            action=(
                f"Build your market positioning around what customers already value most: "
                f"{strengths[0][:100] if strengths else 'your unique offerings'}. "
                f"Differentiate clearly from {', '.join(competitor_names)}."
            ),
            rationale=(
                f"Found {len(confirmed_competitors)} confirmed competitors in your market. "
                f"Customer evidence shows {len(pos_evidence)} positive observations about your business. "
                "Amplifying genuine strengths is more defensible than generic claims."
            ),
            goal_alignment=f"Supports '{dna.primary_goal}' through clearer market differentiation.",
            supporting_evidence_ids=[e.get("id", "") for e in pos_evidence[:8]],
            assumptions="Assumes identified competitors are current and active.",
            limitations="Competitor profiles are based on publicly available information only.",
            confidence_label="medium",
        )

    def _rule_pricing(
        self,
        run_id: str,
        dna: BusinessDNA,
        evidence_list: List[dict],
        ci: dict,
    ) -> Optional[Recommendation]:
        """Generate only if pricing evidence exists and shows a signal."""
        pricing_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") == "pricing"
            and e.get("validation_status") in ("valid", "uncertain")
        ]
        if len(pricing_evidence) < settings.min_evidence_for_recommendation:
            return None

        price_aspects = [
            a for a in ci.get("aspect_sentiments", [])
            if "price" in a.get("aspect", "").lower() or "value" in a.get("aspect", "").lower()
        ]
        if not price_aspects:
            return None

        price_sentiment = price_aspects[0].get("sentiment", "mixed")
        if price_sentiment == "positive":
            action = (
                "Communicate your pricing value clearly in marketing materials. "
                "Customers already perceive good value – make this a visible selling point."
            )
        elif price_sentiment == "negative":
            action = (
                "Review your pricing strategy relative to perceived value. "
                "Consider offering clearer value communication, loyalty rewards, or tiered options."
            )
        else:
            action = (
                "Pricing perception is mixed. Conduct direct customer feedback to understand "
                "price sensitivity and value perception in your specific segment."
            )

        return Recommendation(
            recommendation_id=str(uuid.uuid4()),
            run_id=run_id,
            category="pricing",
            title="Optimize Pricing Communication and Strategy",
            action=action,
            rationale=(
                f"Found {len(pricing_evidence)} pricing-related observations in the market. "
                f"Customer sentiment on pricing is {price_sentiment}."
            ),
            goal_alignment=f"Pricing strategy directly affects '{dna.primary_goal}'.",
            supporting_evidence_ids=[e.get("id", "") for e in pricing_evidence[:6]],
            assumptions="Pricing observations from public sources may not reflect all current prices.",
            limitations="Price data may be incomplete or outdated.",
            confidence_label="low",
        )

    def _rule_positioning(
        self,
        run_id: str,
        dna: BusinessDNA,
        ci: dict,
        evidence_list: List[dict],
    ) -> Optional[Recommendation]:
        """Generate positioning recommendation only if evidence supports it."""
        valid_evidence = [
            e for e in evidence_list
            if e.get("validation_status") == "valid"
        ]
        if len(valid_evidence) < 3:
            return None

        strengths = ci.get("what_customers_like", [])
        if not strengths:
            return None

        return Recommendation(
            recommendation_id=str(uuid.uuid4()),
            run_id=run_id,
            category="positioning",
            title="Clarify Market Positioning Based on Customer Evidence",
            action=(
                f"Define a clear positioning statement that emphasizes what customers consistently value: "
                f"{strengths[0][:120] if strengths else 'your core strengths'}. "
                "Communicate this across all customer touchpoints."
            ),
            rationale=(
                f"Evidence shows customers recognize specific strengths. "
                f"Positioning should reflect what customers actually experience, not only internal claims. "
                f"Supported by {len(valid_evidence)} validated evidence items."
            ),
            goal_alignment=f"Clear positioning directly supports '{dna.primary_goal}'.",
            supporting_evidence_ids=[e.get("id", "") for e in valid_evidence[:6]],
            assumptions="Assumes online evidence is representative of the broader customer perception.",
            limitations="Positioning analysis relies on publicly available information only.",
            confidence_label="low" if len(valid_evidence) < 6 else "medium",
        )

    def _rule_from_opportunity(
        self,
        run_id: str,
        dna: BusinessDNA,
        opportunity: dict,
        evidence_list: List[dict],
    ) -> Optional[Recommendation]:
        """Convert a market opportunity into a strategy recommendation."""
        if opportunity.get("confidence_label") == "insufficient":
            return None

        opp_evidence_ids = opportunity.get("supporting_evidence_ids", [])
        if not opp_evidence_ids:
            return None

        return Recommendation(
            recommendation_id=str(uuid.uuid4()),
            run_id=run_id,
            category=opportunity.get("category", "differentiation"),
            title=f"Act on Opportunity: {opportunity.get('title', 'Market Gap')}",
            action=(
                f"Investigate and act on the following opportunity: {opportunity.get('explanation', '')}. "
                f"Suggested next steps: {'; '.join(opportunity.get('suggested_actions', [])[:2])}"
            ),
            rationale=opportunity.get("detection_reason", "Supported by market evidence."),
            goal_alignment=f"Supports '{dna.primary_goal}'.",
            supporting_evidence_ids=opp_evidence_ids[:6],
            assumptions="Opportunity is based on available public evidence only.",
            limitations=opportunity.get("limitations", "Evidence may be incomplete."),
            confidence_label=opportunity.get("confidence_label", "low"),
        )
