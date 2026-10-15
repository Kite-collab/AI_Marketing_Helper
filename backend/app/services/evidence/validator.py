"""
Evidence validation service.
Applies explicit, documented rules to assign validation status.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List

logger = logging.getLogger(__name__)

# ── Validation rules (documented) ─────────────────────────────────────────────
#
# VALID requires ALL of:
#   1. Claim is not blank
#   2. Source passage exists
#   3. Confidence >= 0.4
#   4. Evidence category is appropriate for source category (no mismatched customer voice)
#   5. Not a duplicate (is_duplicate == False)
#
# UNCERTAIN: claim exists but confidence is 0.25–0.39 OR source is snippet_only
#
# INVALID: claim is blank, confidence < 0.25, or source category mismatch is severe
#


CUSTOMER_VOICE_CATEGORIES = {"customer_preference", "customer_complaint", "customer_experience"}
NON_CUSTOMER_SOURCE_CATEGORIES = {"news", "official_website", "blog_editorial"}


@dataclass
class ValidationResult:
    status: str  # valid | uncertain | invalid
    reasons: List[str] = field(default_factory=list)


class EvidenceValidator:
    """
    Validates individual evidence items using explicit, testable rules.
    Does not combine multiple independent concepts into a single confidence score.
    """

    def validate(
        self,
        claim: str,
        source_passage: str | None,
        evidence_category: str,
        source_category: str,
        confidence: float,
        is_duplicate: bool,
        fetch_status: str,  # fetched | snippet_only | unavailable
    ) -> ValidationResult:
        reasons: list[str] = []
        invalid_flags: list[bool] = []
        uncertain_flags: list[bool] = []

        # ── Rule 1: Claim must not be blank ────────────────────────────────────
        if not claim or not claim.strip():
            reasons.append("Claim is blank.")
            invalid_flags.append(True)

        # ── Rule 2: Source passage required for VALID ──────────────────────────
        if not source_passage:
            reasons.append("No source passage available; evidence is inferred.")
            uncertain_flags.append(True)

        # ── Rule 3: Confidence threshold ───────────────────────────────────────
        if confidence < 0.25:
            reasons.append(f"Confidence {confidence:.2f} is below minimum threshold (0.25).")
            invalid_flags.append(True)
        elif confidence < 0.4:
            reasons.append(f"Confidence {confidence:.2f} is below VALID threshold (0.40).")
            uncertain_flags.append(True)

        # ── Rule 4: Customer voice misclassification ───────────────────────────
        if evidence_category in CUSTOMER_VOICE_CATEGORIES:
            if source_category in NON_CUSTOMER_SOURCE_CATEGORIES:
                reasons.append(
                    f"Customer voice claim from non-customer source ({source_category}). "
                    "News articles and official websites are not customer feedback."
                )
                uncertain_flags.append(True)

        # ── Rule 5: Duplicate evidence ─────────────────────────────────────────
        if is_duplicate:
            reasons.append("Marked as duplicate of another evidence item.")
            uncertain_flags.append(True)

        # ── Rule 6: Snippet-only evidence ─────────────────────────────────────
        if fetch_status == "snippet_only":
            reasons.append("Source page was not fetched; evidence based on search snippet only.")
            uncertain_flags.append(True)
        elif fetch_status == "unavailable":
            reasons.append("Source page was unavailable.")
            uncertain_flags.append(True)

        # ── Determine final status ─────────────────────────────────────────────
        if any(invalid_flags):
            status = "invalid"
        elif any(uncertain_flags):
            status = "uncertain"
        else:
            status = "valid"

        if not reasons:
            reasons.append("All validation rules passed.")

        return ValidationResult(status=status, reasons=reasons)
