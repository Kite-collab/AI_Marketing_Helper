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

        # ── Rule 5: Digital Channels & Lead Generation ────────────────────────
        rec = self._rule_channels(run_id, dna, evidence_list)
        if rec:
            recommendations.append(rec)

        # ── Rule 6: Target Audience Messaging ─────────────────────────────────
        rec = self._rule_targeting(run_id, dna, competitors, evidence_list)
        if rec:
            recommendations.append(rec)

        # ── Rule 7: Opportunity-driven recommendation ─────────────────────────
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
            title="Fix the Main Issues Customers Mention",
            action=(
                f"Focus first on fixing the problems customers talk about most: "
                f"{', '.join(aspect_labels) if aspect_labels else 'service and product quality'}. "
                f"Start with: {complaint_sample[:100]}"
            ),
            rationale=(
                f"Customers repeatedly raised concerns about "
                f"{', '.join(aspect_labels) if aspect_labels else 'service quality'}. "
                "Fixing these builds trust and keeps buyers coming back."
            ),
            goal_alignment=f"Supports your goal ({dna.primary_goal}) by giving buyers a smoother experience.",
            supporting_evidence_ids=neg_evidence_ids[:8],
            assumptions="Assumes online feedback reflects what most of your buyers care about.",
            limitations=(
                "Public online reviews tend to highlight strong experiences only; "
                "asking recent customers directly will confirm what matters most."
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
            title="Show Why Buyers Should Choose You Over Competitors",
            action=(
                f"Put what customers already praise front and center: "
                f"{strengths[0][:100] if strengths else 'your core work'}. "
                f"Make it clear how {dna.name} stands apart from {', '.join(competitor_names)}."
            ),
            rationale=(
                f"With active competitors like {', '.join(competitor_names)} in your market, "
                "highlighting real strengths that customers already value gives buyers a clear reason to contact you."
            ),
            goal_alignment=f"Supports your goal ({dna.primary_goal}) by making your strengths easy to compare.",
            supporting_evidence_ids=[e.get("id", "") for e in pos_evidence[:8]],
            assumptions="Assumes identified competitors are active in the same buyer segment.",
            limitations="Competitor notes come from publicly available pages only.",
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
            title="Make Your Main Strengths Clear Everywhere",
            action=(
                f"Use clear, simple language on your website, listings, and brochures that highlights "
                f"{dna.products_services[:100]} and what customers value: {strengths[0][:100]}."
            ),
            rationale=(
                "Buyers quickly compare multiple businesses online. "
                "Explaining exactly what you do best in plain words helps the right customers choose you faster."
            ),
            goal_alignment=f"Directly supports your goal ({dna.primary_goal}).",
            supporting_evidence_ids=[e.get("id", "") for e in valid_evidence[:6]],
            assumptions="Assumes public information reflects how buyers currently see your business.",
            limitations="Based on publicly available web pages only.",
            confidence_label="low" if len(valid_evidence) < 6 else "medium",
        )

    def _rule_channels(
        self,
        run_id: str,
        dna: BusinessDNA,
        evidence_list: List[dict],
    ) -> Optional[Recommendation]:
        """Generate practical online/lead-gen channel advice when market or business evidence supports it."""
        relevant_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") in ("market_trend", "competitor", "customer_preference")
            and not e.get("is_duplicate", False)
            and e.get("validation_status") in ("valid", "uncertain")
        ]
        if len(relevant_evidence) < settings.min_evidence_for_recommendation:
            return None

        top_offering = dna.products_services.split(",")[0].strip()
        is_b2b = any(
            kw in f"{dna.industry} {dna.target_customer} {dna.primary_goal}".lower()
            for kw in ("b2b", "manufactur", "industrial", "engineering", "enquir", "supplier")
        )
        if is_b2b:
            action = (
                f"Update your website, Google Business profile, and B2B directories (such as IndiaMART/TradeIndia or LinkedIn) "
                f"with clear details on {top_offering or dna.products_services[:80]}, photos of real work, and a fast Request-a-Quote form."
            )
            title = "Make It Easy for Industrial Buyers to Find & Contact You"
        else:
            action = (
                f"Keep your Google Business profile, website, and social pages up to date with clear photos and details of "
                f"{top_offering or dna.products_services[:80]} plus a direct contact or booking link."
            )
            title = "Strengthen Your Online Presence Where Buyers Search"

        return Recommendation(
            recommendation_id=str(uuid.uuid4()),
            run_id=run_id,
            category="channels",
            title=title,
            action=action,
            rationale=(
                f"Market research shows buyers actively search online and compare suppliers for {dna.industry}. "
                "Clear product pages and an easy enquiry option turn searches into real leads."
            ),
            goal_alignment=f"Directly supports your goal ({dna.primary_goal}).",
            supporting_evidence_ids=[e.get("id", "") for e in relevant_evidence[:6]],
            assumptions="Assumes your target buyers check search results or directories before reaching out.",
            limitations="Based on public industry listings; lead quality improves as you add real project examples.",
            confidence_label="medium" if len(relevant_evidence) >= 5 else "low",
        )

    def _rule_targeting(
        self,
        run_id: str,
        dna: BusinessDNA,
        competitors: List[dict],
        evidence_list: List[dict],
    ) -> Optional[Recommendation]:
        """Generate target-buyer outreach advice when sector/competitor evidence exists."""
        sector_evidence = [
            e for e in evidence_list
            if e.get("evidence_category") in ("market_trend", "competitor")
            and not e.get("is_duplicate", False)
            and e.get("validation_status") in ("valid", "uncertain")
        ]
        if len(sector_evidence) < settings.min_evidence_for_recommendation:
            return None

        target_short = dna.target_customer.split(",")[0].strip()
        return Recommendation(
            recommendation_id=str(uuid.uuid4()),
            run_id=run_id,
            category="targeting",
            title=f"Focus Outreach Directly on {target_short.title()}",
            action=(
                f"Build a short capability sheet or landing page tailored specifically for {dna.target_customer[:100]}, "
                f"showing how {dna.name} delivers {dna.products_services[:90]} reliably and on time."
            ),
            rationale=(
                f"In {dna.industry}, buyers look for proven experience in their exact application before sending an enquiry. "
                "Speaking directly to their needs makes outreach much more effective than generic messaging."
            ),
            goal_alignment=f"Helps reach the right buyers for '{dna.primary_goal}'.",
            supporting_evidence_ids=[e.get("id", "") for e in sector_evidence[:6]],
            assumptions="Assumes your priority buyer segment has distinct technical or quality requirements.",
            limitations="Effectiveness should be tracked by counting qualified enquiries from your target buyer group.",
            confidence_label="low" if len(competitors) == 0 else "medium",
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
            title=opportunity.get("title", "Market Opportunity"),
            action=(
                f"{opportunity.get('explanation', '')} "
                f"Next steps: {'; '.join(opportunity.get('suggested_actions', [])[:2])}"
            ),
            rationale=opportunity.get("detection_reason", "Supported by market research."),
            goal_alignment=f"Supports '{dna.primary_goal}'.",
            supporting_evidence_ids=opp_evidence_ids[:6],
            assumptions="Based on publicly available web research only.",
            limitations=opportunity.get("limitations", "Public data may be incomplete."),
            confidence_label=opportunity.get("confidence_label", "low"),
        )
