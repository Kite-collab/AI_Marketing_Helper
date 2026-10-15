"""
Strategy validation service.
Validates recommendation quality before displaying on dashboard.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List

from app.services.strategy.engine import Recommendation

logger = logging.getLogger(__name__)


@dataclass
class ValidationOutcome:
    status: str  # approved | needs_review | rejected
    reasons: List[str] = field(default_factory=list)


class StrategyValidator:
    """
    Validates recommendations using explicit, documentable rules.
    Validation proves the recommendation meets quality criteria.
    It does NOT prove real-world effectiveness.
    """

    MIN_EVIDENCE_IDS = 1
    MAX_TITLE_LEN = 120
    MAX_ACTION_LEN = 800

    def validate(self, rec: Recommendation, all_evidence_ids: set[str]) -> ValidationOutcome:
        """Apply validation rules. Returns ValidationOutcome."""
        reasons: list[str] = []
        reject_flags: list[bool] = []
        review_flags: list[bool] = []

        # ── Rule 1: Required fields present ───────────────────────────────────
        if not rec.title or not rec.title.strip():
            reasons.append("Title is missing.")
            reject_flags.append(True)
        if not rec.action or not rec.action.strip():
            reasons.append("Action is missing.")
            reject_flags.append(True)
        if not rec.rationale or not rec.rationale.strip():
            reasons.append("Rationale is missing.")
            reject_flags.append(True)

        # ── Rule 2: Evidence references present and valid ──────────────────────
        if len(rec.supporting_evidence_ids) < self.MIN_EVIDENCE_IDS:
            reasons.append(f"Fewer than {self.MIN_EVIDENCE_IDS} supporting evidence reference(s).")
            reject_flags.append(True)

        # Check that at least one referenced evidence ID is actually known
        if rec.supporting_evidence_ids and all_evidence_ids:
            valid_refs = [eid for eid in rec.supporting_evidence_ids if eid in all_evidence_ids]
            if not valid_refs:
                reasons.append("No supporting evidence IDs match known evidence records.")
                reject_flags.append(True)

        # ── Rule 3: Confidence label is explicit ───────────────────────────────
        if rec.confidence_label not in ("high", "medium", "low"):
            reasons.append(f"Invalid confidence_label: {rec.confidence_label!r}")
            review_flags.append(True)

        # ── Rule 4: Category is a known strategy category ──────────────────────
        known_categories = {
            "positioning", "targeting", "differentiation",
            "pricing", "customer_experience", "channels",
        }
        if rec.category not in known_categories:
            reasons.append(f"Unknown strategy category: {rec.category!r}")
            review_flags.append(True)

        # ── Rule 5: Limitations documented ────────────────────────────────────
        if not rec.limitations:
            reasons.append("Limitations field is empty. All recommendations must document their limitations.")
            review_flags.append(True)

        # ── Rule 6: No generic-only content ───────────────────────────────────
        generic_phrases = [
            "improve your business",
            "grow your revenue",
            "be the best",
            "increase sales",
        ]
        action_lower = rec.action.lower()
        for phrase in generic_phrases:
            if phrase in action_lower and not rec.supporting_evidence_ids:
                reasons.append(f"Action contains generic phrase ({phrase!r}) without evidence support.")
                review_flags.append(True)
                break

        # ── Determine final status ─────────────────────────────────────────────
        if any(reject_flags):
            status = "rejected"
        elif any(review_flags):
            status = "needs_review"
        else:
            status = "approved"

        if not reasons:
            reasons.append("All validation rules passed.")

        logger.debug("Validation [%s] %r → %s", rec.recommendation_id[:8], rec.title, status)
        return ValidationOutcome(status=status, reasons=reasons)

    def validate_batch(
        self, recommendations: List[Recommendation], all_evidence_ids: set[str]
    ) -> List[Recommendation]:
        """Validate all recommendations and update their status in place."""
        for rec in recommendations:
            outcome = self.validate(rec, all_evidence_ids)
            rec.validation_status = outcome.status
            rec.validation_reasons = outcome.reasons

        approved = sum(1 for r in recommendations if r.validation_status == "approved")
        logger.info(
            "StrategyValidator: %d recommendations, %d approved, %d rejected",
            len(recommendations),
            approved,
            sum(1 for r in recommendations if r.validation_status == "rejected"),
        )
        return recommendations
