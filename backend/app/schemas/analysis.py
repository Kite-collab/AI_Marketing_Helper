"""Pydantic schemas for search results and evidence."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


# ── Search / Source schemas ────────────────────────────────────────────────────

class SearchResult(BaseModel):
    result_id: str
    run_id: str
    query_id: str
    search_query: str
    title: Optional[str] = None
    url: str
    content: Optional[str] = None
    engine: str = "tavily"
    discovered_at: datetime
    source_metadata: Dict[str, Any] = {}


class SourceResponse(BaseModel):
    id: str
    run_id: str
    url: str
    domain: Optional[str] = None
    title: Optional[str] = None
    source_category: Optional[str] = None
    classification_rationale: Optional[str] = None
    fetch_status: Optional[str] = None
    relevance_score: float
    quality_score: float
    final_score: float
    snippet: Optional[str] = None

    class Config:
        from_attributes = True


# ── Evidence schemas ───────────────────────────────────────────────────────────

class EvidenceResponse(BaseModel):
    id: str
    run_id: str
    source_id: Optional[str] = None
    claim: str
    source_passage: Optional[str] = None
    evidence_category: str
    source_url: Optional[str] = None
    source_category: Optional[str] = None
    is_direct: bool
    extraction_method: Optional[str] = None
    validation_status: str
    validation_reason: Optional[str] = None
    confidence: float
    is_duplicate: bool

    class Config:
        from_attributes = True


# ── Customer Intelligence schemas ──────────────────────────────────────────────

class AspectSentiment(BaseModel):
    aspect: str
    sentiment: str  # positive | negative | mixed | insufficient
    mentions: int
    summary: str
    evidence_ids: List[str] = []


class CustomerIntelligenceResponse(BaseModel):
    run_id: str
    what_customers_like: List[str] = []
    what_customers_dislike: List[str] = []
    frequently_mentioned: List[str] = []
    customer_priorities: List[str] = []
    recurring_complaints: List[str] = []
    aspect_sentiments: List[AspectSentiment] = []
    business_implications: List[str] = []
    evidence_count: int = 0
    confidence_label: str = "insufficient"


# ── Competitor schemas ─────────────────────────────────────────────────────────

class CompetitorResponse(BaseModel):
    id: str
    run_id: str
    canonical_name: str
    aliases: List[str] = []
    location: Optional[str] = None
    industry: Optional[str] = None
    offerings: List[str] = []
    confirmation_status: str  # confirmed | plausible | rejected
    relevance_score: float
    score_breakdown: Dict[str, Any] = {}
    evidence_references: List[str] = []
    description: Optional[str] = None


# ── Opportunity schemas ────────────────────────────────────────────────────────

class OpportunityResponse(BaseModel):
    id: str
    run_id: str
    title: str
    category: str
    explanation: str
    detection_reason: str
    confidence_label: str  # high | medium | low | insufficient
    limitations: str
    suggested_actions: List[str] = []
    supporting_evidence_ids: List[str] = []


# ── Strategy / Recommendation schemas ─────────────────────────────────────────

class RecommendationResponse(BaseModel):
    id: str
    run_id: str
    category: str
    title: str
    action: str
    rationale: str
    goal_alignment: str
    supporting_evidence_ids: List[str] = []
    marketing_theory_refs: List[str] = []
    assumptions: str
    limitations: str
    confidence_label: str
    validation_status: str  # approved | needs_review | rejected
    validation_reasons: List[str] = []
    groq_explanation: Optional[str] = None


# ── Knowledge base schemas ─────────────────────────────────────────────────────

class KnowledgeBaseStatus(BaseModel):
    available: bool
    document_name: Optional[str] = None
    chunk_count: int = 0
    embedding_model: Optional[str] = None
    ingested_at: Optional[datetime] = None
    message: str
