"""
Groq explanation layer.
Explains validated recommendations in plain language.
Does NOT invent evidence, sources, or competitors.
Falls back gracefully to deterministic explanation if Groq is unavailable.
"""
from __future__ import annotations

import logging
from typing import Optional

from app.core.config import settings
from app.services.strategy.engine import Recommendation

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a clear, honest marketing advisor explaining analysis findings to a small business owner.

Rules you must follow:
1. Only discuss what is provided in the structured data below.
2. Do NOT invent customer reviews, prices, competitor names, or market trends.
3. Do NOT guarantee revenue improvements or business success.
4. Be specific, concise, and practical.
5. If evidence is limited, say so honestly.
6. Write in plain English (2-4 sentences maximum for the explanation).
"""


class GroqExplainer:
    """
    Uses Groq to explain validated recommendations in natural language.
    If Groq fails or is unavailable, returns a safe deterministic fallback.
    The fallback never invents data.
    """

    def explain_recommendation(
        self,
        rec: Recommendation,
        evidence_samples: list[str],
    ) -> str:
        """
        Explain a recommendation using Groq.
        Always returns a string – never raises.
        """
        if not settings.groq_available:
            return self._fallback_explanation(rec)

        try:
            return self._groq_explain(rec, evidence_samples)
        except Exception as exc:
            logger.warning("Groq explanation failed for %s: %s", rec.recommendation_id[:8], exc)
            return self._fallback_explanation(rec)

    def _groq_explain(self, rec: Recommendation, evidence_samples: list[str]) -> str:
        from groq import Groq  # type: ignore

        client = Groq(api_key=settings.require_groq())

        evidence_block = "\n".join(f"- {e[:200]}" for e in evidence_samples[:5]) or "No specific evidence samples available."

        user_message = f"""
RECOMMENDATION:
Category: {rec.category}
Title: {rec.title}
Action: {rec.action}
Rationale: {rec.rationale}
Confidence: {rec.confidence_label}
Limitations: {rec.limitations}

SUPPORTING EVIDENCE SAMPLES:
{evidence_block}

In 2-4 sentences, explain to a business owner WHY this recommendation matters and what they should consider first.
Do not repeat the action verbatim. Be specific and honest about limitations.
"""

        response = client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            max_tokens=300,
            temperature=0.3,
        )

        text = response.choices[0].message.content or ""
        text = text.strip()

        # Basic schema validation – ensure it's non-empty
        if not text:
            raise ValueError("Groq returned empty explanation")

        return text

    def _fallback_explanation(self, rec: Recommendation) -> str:
        """Safe deterministic explanation built from validated fields. Does not invent data."""
        confidence_text = {
            "high": "Strong evidence supports this recommendation.",
            "medium": "Moderate evidence supports this recommendation.",
            "low": "Limited evidence is available; treat this as a direction to investigate.",
        }.get(rec.confidence_label, "Evidence strength is unknown.")

        return (
            f"{rec.rationale} "
            f"{confidence_text} "
            f"Note: {rec.limitations}"
        )
