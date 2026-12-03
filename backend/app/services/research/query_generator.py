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

    def _short_location(self, location: str) -> str:
        """Keep a concise city/region for broader search queries while preserving city name."""
        parts = [p.strip() for p in location.split(",") if p.strip()]
        if len(parts) <= 2:
            return location
        # Prefer the last 2-3 parts before country if available (e.g. "Pune, Maharashtra")
        if len(parts) >= 3 and parts[-1].lower() in {"india", "usa", "uk", "canada", "australia"}:
            return ", ".join(parts[-3:-1])
        return ", ".join(parts[:2])

    def _clean_industry(self, industry: str) -> str:
        """Normalize slash-separated industry labels for cleaner web searches."""
        return " ".join(part.strip() for part in industry.replace("/", " ").split() if part.strip())

    def _top_offerings(self, products_services: str) -> str:
        """Extract up to the first two comma-separated offerings for targeted search."""
        items = [p.strip() for p in products_services.split(",") if p.strip()]
        return " ".join(items[:2])

    def generate(self, dna: BusinessDNA) -> List[ResearchQuery]:
        """Return a deduplicated list of ResearchQuery objects."""
        raw: List[tuple[str, str, str]] = []  # (query, category, purpose)

        name = dna.name.strip()
        industry = self._clean_industry(dna.industry.strip())
        location = dna.location.strip()
        short_loc = self._short_location(location)
        target = dna.target_customer.strip()
        products = dna.products_services.strip()
        top_products = self._top_offerings(products)
        goal = dna.primary_goal.strip()
        is_b2b = any(
            kw in f"{industry} {target} {goal}".lower()
            for kw in ("b2b", "manufactur", "industrial", "engineering", "enterprise", "supplier", "wholesale")
        )

        # ── Business identity ─────────────────────────────────────────────────
        raw.append((f'"{name}" {short_loc}', "business_identity",
                    "Verify business exists and find official information"))
        raw.append((f'"{name}" {top_products} {short_loc}', "business_identity",
                    "Find official offerings and directory listings for the business"))
        if dna.website_url:
            raw.append((f'site:{dna.website_url} OR "{name}" official', "business_identity",
                        "Check official website content"))

        # ── Customer voice ────────────────────────────────────────────────────
        raw.append((f'"{name}" reviews {short_loc}', "customer_reviews",
                    "Find customer reviews of the specific business"))
        raw.append((f'{name} {short_loc} reviews', "customer_reviews",
                    "Find customer reviews even if online name differs slightly"))
        raw.append((f'"{name}" customer feedback {short_loc}', "customer_reviews",
                    "Find direct customer feedback"))
        if not is_b2b:
            raw.append((f'"{name}" complaints problems {short_loc}', "customer_reviews",
                        "Find customer complaints"))
            raw.append((f'best {industry} {short_loc} reviews', "customer_reviews",
                        "Find top-rated businesses in the same category"))
        else:
            raw.append((f'{top_products} buyer requirements reviews {short_loc}', "customer_reviews",
                        "Find B2B buyer expectations and vendor feedback"))

        # ── Competitor discovery ───────────────────────────────────────────────
        if is_b2b and top_products:
            raw.append((f'top {top_products} manufacturers suppliers {short_loc}', "competitor_discovery",
                        "Discover B2B competitors offering similar products"))
            raw.append((f'{industry} companies in {short_loc}', "competitor_discovery",
                        "Find competing companies in the same sector and region"))
        else:
            raw.append((f'best {industry} in {short_loc}', "competitor_discovery",
                        "Discover leading competitors by industry/location"))
            raw.append((f'top {industry} {short_loc} ranking', "competitor_discovery",
                        "Find ranked competitors"))
            raw.append((f'popular {industry} near {short_loc}', "competitor_discovery",
                        "Discover nearby competitors"))
        if dna.known_competitors:
            for comp in dna.known_competitors.split(",")[:3]:
                comp = comp.strip()
                if comp:
                    raw.append((f'"{comp}" {short_loc} reviews', "competitor_discovery",
                                f"Research known competitor: {comp}"))

        # ── Pricing ───────────────────────────────────────────────────────────
        raw.append((f'{top_products or industry} {short_loc} pricing cost', "pricing",
                    "Find pricing benchmarks in the market"))

        # ── Target customer ───────────────────────────────────────────────────
        raw.append((f'how {target} choose {top_products or industry} suppliers', "target_customer",
                    "Understand target customer buying criteria"))
        raw.append((f'{target} {industry} pain points {short_loc}', "target_customer",
                    "Understand customer challenges and expectations"))

        # ── Market trends ──────────────────────────────────────────────────────
        loc_parts = [p.strip() for p in location.split(",") if p.strip()]
        market_region = loc_parts[-1] if len(loc_parts) >= 3 else short_loc
        raw.append((f'{top_products or industry} market demand trends {market_region}', "market_trends",
                    "Identify current market trends"))
        raw.append((f'{industry} growth opportunities {short_loc}', "market_trends",
                    "Identify market opportunities"))

        # ── Goal-specific ──────────────────────────────────────────────────────
        goal_lower = goal.lower()
        if any(kw in goal_lower for kw in ("online", "digital", "enquir", "lead", "acquisition")):
            raw.append((f'how {industry} companies generate B2B leads online marketing', "market_trends",
                        "Research effective lead-generation channels for this sector"))
        if "loyal" in goal_lower or "retention" in goal_lower:
            raw.append((f'{industry} customer loyalty retention strategies {short_loc}', "target_customer",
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
