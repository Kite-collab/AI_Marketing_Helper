"""
Groq explanation layer.
Explains validated recommendations in plain language.
Does NOT invent evidence, sources, or competitors.
Falls back gracefully to deterministic explanation if Groq is unavailable.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from app.core.config import settings
from app.services.strategy.engine import Recommendation

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a friendly, practical business advisor explaining next steps to a busy business owner.

Rules you must follow:
1. Write in very simple, everyday English — short sentences, easy words, zero marketing jargon (do NOT say things like "evidence items", "touchpoints", "positioning statement", or "value proposition").
2. Only use facts from the business profile and findings below. Do NOT invent reviews, prices, competitor names, or fake numbers.
3. Ignore any off-topic web snippets (for example, shopping mall or restaurant reviews) that clearly do not match the business's real industry and products.
4. Do NOT mention internal counts like "324 evidence items".
5. Keep it practical: in 2-3 short sentences, explain WHY this matters for this exact business and ONE clear step they can take this week.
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
        dna: Optional[Any] = None,
    ) -> str:
        """
        Explain a recommendation using Groq.
        Always returns a string – never raises.
        """
        if not settings.groq_available:
            return self._fallback_explanation(rec)

        try:
            return self._groq_explain(rec, evidence_samples, dna)
        except Exception as exc:
            logger.warning("Groq explanation failed for %s: %s", rec.recommendation_id[:8], exc)
            return self._fallback_explanation(rec)

    def _groq_explain(
        self,
        rec: Recommendation,
        evidence_samples: list[str],
        dna: Optional[Any] = None,
    ) -> str:
        from groq import Groq  # type: ignore

        client = Groq(api_key=settings.require_groq())

        evidence_block = "\n".join(f"- {e[:200]}" for e in evidence_samples[:5]) or "No specific samples available."
        business_block = ""
        if dna is not None:
            business_block = f"""
BUSINESS PROFILE:
Name: {getattr(dna, 'name', '')}
Industry: {getattr(dna, 'industry', '')}
Location: {getattr(dna, 'location', '')}
Products/Services: {getattr(dna, 'products_services', '')}
Target Customers: {getattr(dna, 'target_customer', '')}
Primary Goal: {getattr(dna, 'primary_goal', '')}
"""

        user_message = f"""{business_block}
RECOMMENDATION:
Category: {rec.category}
Title: {rec.title}
Action: {rec.action}
Why it matters: {rec.rationale}
Confidence: {rec.confidence_label}

FINDINGS FROM WEB RESEARCH:
{evidence_block}

Write 2-3 simple, friendly sentences for the owner of this business explaining what to do first and how it helps their goal.
Use plain everyday words. Skip any snippet that does not fit their real products/services.
"""

        response = client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            max_tokens=260,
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
            "high": "This is backed by strong public data.",
            "medium": "This is backed by moderate public data.",
            "low": "Public data here is limited, so treat this as a practical starting point to test.",
        }.get(rec.confidence_label, "")

        return f"{rec.rationale} {confidence_text}".strip()
