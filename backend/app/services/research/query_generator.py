"""
Research query generator.
Deterministic, bounded query set based on BusinessDNA.
No LLM involved – keeps query generation independent of providers.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import List

from app.schemas.business import BusinessDNA
from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ResearchQuery:
    query_id: str
    query: str
    category: str
    purpose: str


class QueryGenerator:
    """
    Generates a bounded, deterministic set of search queries for a business.

    Design decisions:
    - Max queries capped by settings.max_queries_per_run
    - Queries grouped by category for source classification hints
    - No duplicates: queries are deduplicated by normalized text
    - Query generation is pure (no network calls, no randomness)
    """

    CATEGORIES = [
        "business_identity",
        "customer_reviews",
        "competitor_discovery",
        "market_trends",
        "pricing",
        "target_customer",
        "local_market",
    ]

    def generate(self, dna: BusinessDNA) -> List[ResearchQuery]:
        """Return a deduplicated list of ResearchQuery objects."""
        raw: List[tuple[str, str, str]] = []  # (query, category, purpose)

        name = dna.name.strip()
        industry = dna.industry.strip()
        location = dna.location.strip()
        target = dna.target_customer.strip()
        products = dna.products_services.strip()
        goal = dna.primary_goal.strip()

        # ── Business identity ─────────────────────────────────────────────────
        raw.append((f'"{name}" {location}', "business_identity",
                    "Verify business exists and find official information"))
        raw.append((f'"{name}" reviews {location}', "customer_reviews",
                    "Find customer reviews of the specific business"))
        if dna.website_url:
            raw.append((f'site:{dna.website_url} OR "{name}" official', "business_identity",
                        "Check official website content"))

        # ── Customer voice ────────────────────────────────────────────────────
        raw.append((f'"{name}" customer feedback {location}', "customer_reviews",
                    "Find direct customer feedback"))
        raw.append((f'"{name}" complaints problems {location}', "customer_reviews",
                    "Find customer complaints"))
        raw.append((f'best {industry} {location} reviews', "customer_reviews",
                    "Find top-rated businesses in the same category"))

        # ── Competitor discovery ───────────────────────────────────────────────
        raw.append((f'best {industry} in {location}', "competitor_discovery",
                    "Discover leading competitors by industry/location"))
        raw.append((f'top {industry} {location} ranking', "competitor_discovery",
                    "Find ranked competitors"))
        raw.append((f'popular {industry} near {location}', "competitor_discovery",
                    "Discover nearby competitors"))
        if dna.known_competitors:
            for comp in dna.known_competitors.split(",")[:3]:
                comp = comp.strip()
                if comp:
                    raw.append((f'"{comp}" {location} reviews', "competitor_discovery",
                                f"Research known competitor: {comp}"))

        # ── Pricing ───────────────────────────────────────────────────────────
        raw.append((f'{industry} {location} prices cost', "pricing",
                    "Find pricing benchmarks in the market"))
        raw.append((f'{industry} pricing {location} affordable expensive', "pricing",
                    "Understand price perception in the market"))

        # ── Target customer ───────────────────────────────────────────────────
        raw.append((f'{target} {industry} preferences {location}', "target_customer",
                    "Understand target customer preferences"))
        raw.append((f'what {target} look for in {industry}', "target_customer",
                    "Understand target customer decision criteria"))

        # ── Market trends ──────────────────────────────────────────────────────
        raw.append((f'{industry} trends {location} 2024 2025', "market_trends",
                    "Identify current market trends"))
        raw.append((f'{industry} market opportunities {location}', "market_trends",
                    "Identify market opportunities"))
        raw.append((f'growing {industry} business {location}', "market_trends",
                    "Understand growth dynamics"))

        # ── Goal-specific ──────────────────────────────────────────────────────
        if "online" in goal.lower() or "digital" in goal.lower():
            raw.append((f'{industry} online presence {location} social media', "market_trends",
                        "Research digital presence in the industry"))
        if "loyal" in goal.lower() or "retention" in goal.lower():
            raw.append((f'{industry} customer loyalty programs {location}', "target_customer",
                        "Research loyalty strategies"))

        # ── Deduplicate by normalized text ────────────────────────────────────
        seen: set[str] = set()
        queries: List[ResearchQuery] = []
        limit = settings.max_queries_per_run

        for (q, cat, purpose) in raw:
            key = " ".join(q.lower().split())
            if key not in seen:
                seen.add(key)
                queries.append(ResearchQuery(
                    query_id=str(uuid.uuid4()),
                    query=q,
                    category=cat,
                    purpose=purpose,
                ))
            if len(queries) >= limit:
                break

        logger.info("Generated %d queries (limit %d) for business %r",
                    len(queries), limit, name)
        return queries
