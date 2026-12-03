"""
Analysis Pipeline Orchestrator.
Coordinates all pipeline stages for a single run.
Explicit run_id passed to every stage – no global state.
"""
from __future__ import annotations

import json
import logging
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from typing import List

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.business import Business
from app.models.source import Source
from app.models.evidence import Evidence
from app.schemas.business import BusinessDNA
from app.services.run_manager import RunManager
from app.services.research import (
    QueryGenerator, TavilySearchProvider, FakeSearchProvider,
    SourceClassifier, SourceRanker, PageFetcher, SearchProviderError,
)
from app.services.evidence import (
    EvidenceExtractor, EvidenceValidator, Deduplicator, PatternAnalyzer,
    CustomerIntelligenceService,
)
from app.services.competitors import CompetitorDiscoveryService
from app.services.strategy import (
    OpportunityEngine, StrategyEngine, StrategyValidator, GroqExplainer,
)
from app.services.knowledge import MarketingRAGService

logger = logging.getLogger(__name__)


class AnalysisPipeline:
    """
    Orchestrates the full analysis pipeline for one run.
    Each stage writes its output to the run's artifact directory.
    Run isolation is enforced by always using the explicit run_id.
    """

    def __init__(self, db: Session, search_provider=None):
        self.db = db
        self.run_manager = RunManager(db)
        self._search_provider = search_provider  # Inject for testing

    def run(self, run_id: str) -> dict:
        """Execute the full pipeline. Returns a summary dict."""
        run = self.run_manager.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id!r} not found")

        # Load BusinessDNA from the frozen snapshot
        dna = BusinessDNA.model_validate_json(run.business_dna_snapshot)

        self.run_manager.update_run_status(run_id, "running")

        try:
            summary = self._execute_pipeline(run_id, dna)
            has_warnings = summary.get("has_warnings", False)
            self.run_manager.update_run_status(
                run_id,
                "completed_with_warnings" if has_warnings else "completed"
            )
            return summary
        except Exception as exc:
            logger.exception("Pipeline failed for run %s: %s", run_id, exc)
            self.run_manager.update_run_status(run_id, "failed", error_message=str(exc)[:1000])
            raise

    def _execute_pipeline(self, run_id: str, dna: BusinessDNA) -> dict:
        warnings: List[str] = []

        # ── Phase 1: Query Generation ─────────────────────────────────────────
        self.run_manager.start_stage(run_id, "query_generation")
        try:
            query_gen = QueryGenerator()
            queries = query_gen.generate(dna)
            self.run_manager.save_artifact(run_id, "discovery/queries.json",
                                           [{"query_id": q.query_id, "query": q.query,
                                             "category": q.category, "purpose": q.purpose}
                                            for q in queries])
            self.run_manager.update_run_counts(run_id, query_count=len(queries))
            self.run_manager.complete_stage(run_id, "query_generation",
                                            f"Generated {len(queries)} queries")
        except Exception as exc:
            self.run_manager.fail_stage(run_id, "query_generation", str(exc))
            raise

        # ── Phase 2: Web Search ───────────────────────────────────────────────
        self.run_manager.start_stage(run_id, "web_search")
        all_search_results = []
        search_provider = self._get_search_provider()

        if search_provider is None:
            self.run_manager.skip_stage(run_id, "web_search",
                                        "TAVILY_API_KEY not set. Set it in backend/.env to enable research.")
            warnings.append("Web search skipped: TAVILY_API_KEY not configured.")
        else:
            try:
                for query in queries:
                    try:
                        results = search_provider.search(
                            query.query, run_id, query.query_id,
                            max_results=settings.max_search_results_per_query
                        )
                        for r in results:
                            all_search_results.append({
                                "result_id": r.result_id,
                                "query_id": query.query_id,
                                "search_query": r.search_query,
                                "query_category": query.category,
                                "title": r.title,
                                "url": r.url,
                                "content": r.content,
                                "engine": r.engine,
                                "discovered_at": r.discovered_at.isoformat(),
                            })
                    except SearchProviderError as exc:
                        if exc.is_auth_error:
                            raise
                        logger.warning("Search failed for query %r: %s", query.query[:50], exc)
                        warnings.append(f"Search failed for query: {query.query[:50]}")

                self.run_manager.save_artifact(run_id, "discovery/search_results.json", all_search_results)
                self.run_manager.update_run_counts(run_id, search_result_count=len(all_search_results))
                self.run_manager.complete_stage(run_id, "web_search",
                                                f"Found {len(all_search_results)} results")
            except SearchProviderError as exc:
                if exc.is_auth_error:
                    self.run_manager.fail_stage(run_id, "web_search", str(exc))
                    raise RuntimeError(str(exc))
                self.run_manager.fail_stage(run_id, "web_search", str(exc))
                raise

        # ── Phase 3: Source Classification ────────────────────────────────────
        self.run_manager.start_stage(run_id, "source_classification")
        classifier = SourceClassifier()
        classified_sources = []
        seen_urls: set[str] = set()

        for r in all_search_results:
            url = r.get("url", "")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)

            from urllib.parse import urlparse
            domain = urlparse(url).netloc.lower().lstrip("www.")
            classification = classifier.classify(url, r.get("title"))

            classified_sources.append({
                "source_id": str(uuid.uuid4()),
                "run_id": run_id,
                "url": url,
                "domain": domain,
                "title": r.get("title"),
                "snippet": r.get("content", "")[:2000],
                "source_category": classification.source_category,
                "classification_rationale": classification.rationale,
                "query_category": r.get("query_category", ""),
                "search_query": r.get("search_query"),
                "discovered_at": r.get("discovered_at"),
            })

        self.run_manager.save_artifact(run_id, "sources/classified.json", classified_sources)
        self.run_manager.complete_stage(run_id, "source_classification",
                                        f"Classified {len(classified_sources)} sources")

        # ── Phase 4: Source Ranking ────────────────────────────────────────────
        self.run_manager.start_stage(run_id, "source_ranking")
        ranker = SourceRanker()
        ranked = ranker.rank_and_select(classified_sources, dna, max_sources=settings.max_sources_per_run)
        ranked_sources = []
        for s in ranked:
            base = next((cs for cs in classified_sources if cs["url"] == s.url), {})
            base["relevance_score"] = s.business_relevance
            base["quality_score"] = s.source_quality
            base["final_score"] = s.final_score
            base["score_breakdown"] = json.dumps(s.score_breakdown)
            ranked_sources.append(base)

        self.run_manager.save_artifact(run_id, "sources/ranked.json", ranked_sources)
        self.run_manager.update_run_counts(run_id, source_count=len(ranked_sources))
        self.run_manager.complete_stage(run_id, "source_ranking",
                                        f"Selected {len(ranked_sources)} top sources")

        # ── Phase 5: Page Fetching ─────────────────────────────────────────────
        self.run_manager.start_stage(run_id, "page_fetching")
        fetcher = PageFetcher()
        fetched_count = 0
        for source in ranked_sources:
            fetch_result = fetcher.fetch(source["url"], source.get("snippet"))
            source["fetch_status"] = fetch_result.status
            source["fetched_content"] = fetch_result.content
            source["fetch_timestamp"] = fetch_result.fetch_timestamp.isoformat() if fetch_result.fetch_timestamp else None
            if fetch_result.status == "fetched":
                fetched_count += 1

        self.run_manager.save_artifact(run_id, "sources/fetched.json", ranked_sources)
        self.run_manager.update_run_counts(run_id, fetched_source_count=fetched_count)
        self.run_manager.complete_stage(run_id, "page_fetching",
                                        f"Fetched {fetched_count}/{len(ranked_sources)} pages")

        # ── Phase 6: Evidence Extraction & Validation ──────────────────────────
        self.run_manager.start_stage(run_id, "evidence_extraction")
        extractor = EvidenceExtractor()
        validator = EvidenceValidator()
        deduplicator = Deduplicator()
        all_evidence = []

        for source in ranked_sources:
            content = source.get("fetched_content") or source.get("snippet") or ""
            is_fetched = source.get("fetch_status") == "fetched"
            source_cat = source.get("source_category", "other")

            claims = extractor.extract_from_text(content, source_cat, is_fetched)
            for claim in claims:
                ev = {
                    "id": claim.claim_id,
                    "run_id": run_id,
                    "source_id": source.get("source_id", ""),
                    "claim": claim.claim,
                    "source_passage": claim.source_passage,
                    "evidence_category": claim.evidence_category,
                    "source_url": source.get("url"),
                    "source_category": source_cat,
                    "is_direct": claim.is_direct,
                    "extraction_method": claim.extraction_method,
                    "confidence": claim.confidence,
                    "fetch_status": source.get("fetch_status", "unavailable"),
                    "is_duplicate": False,
                }
                # Validate
                validation = validator.validate(
                    claim.claim, claim.source_passage,
                    claim.evidence_category, source_cat,
                    claim.confidence, False,
                    source.get("fetch_status", "unavailable")
                )
                ev["validation_status"] = validation.status
                ev["validation_reason"] = "; ".join(validation.reasons)
                all_evidence.append(ev)

        # Deduplicate
        all_evidence = deduplicator.deduplicate(all_evidence)

        # Re-validate duplicates
        for ev in all_evidence:
            if ev.get("is_duplicate"):
                result = validator.validate(
                    ev["claim"], ev.get("source_passage"),
                    ev["evidence_category"], ev.get("source_category", "other"),
                    ev["confidence"], True,
                    ev.get("fetch_status", "unavailable")
                )
                ev["validation_status"] = result.status
                ev["validation_reason"] = "; ".join(result.reasons)

        self.run_manager.save_artifact(run_id, "evidence/all_evidence.json", all_evidence)
        self.run_manager.update_run_counts(run_id, evidence_count=len(all_evidence))
        self.run_manager.complete_stage(run_id, "evidence_extraction",
                                        f"Extracted {len(all_evidence)} evidence items")
        self.run_manager.complete_stage(run_id, "evidence_validation",
                                        f"Validated {len(all_evidence)} items")

        # ── Phase 7: Pattern Analysis ──────────────────────────────────────────
        pattern_analyzer = PatternAnalyzer()
        patterns = pattern_analyzer.analyze_patterns(all_evidence)
        self.run_manager.save_artifact(run_id, "evidence/patterns.json",
                                       [vars(p) for p in patterns])

        # ── Phase 8: Customer Intelligence ────────────────────────────────────
        self.run_manager.start_stage(run_id, "customer_intelligence")
        ci_service = CustomerIntelligenceService()
        ci = ci_service.analyze(run_id, all_evidence, dna=dna)
        ci_dict = vars(ci)
        self.run_manager.save_artifact(run_id, "customer_intelligence.json", ci_dict)
        self.run_manager.complete_stage(run_id, "customer_intelligence",
                                        f"Analyzed {ci.evidence_count} customer evidence items")

        # ── Phase 9: Competitor Discovery ─────────────────────────────────────
        self.run_manager.start_stage(run_id, "competitor_discovery")
        comp_service = CompetitorDiscoveryService()
        competitors = comp_service.discover(run_id, dna, ranked_sources, all_evidence)
        competitors_dict = [vars(c) for c in competitors]
        self.run_manager.save_artifact(run_id, "competitor_analysis.json", competitors_dict)
        self.run_manager.complete_stage(run_id, "competitor_discovery",
                                        f"Found {len(competitors)} competitors")

        # ── Phase 10: Evidence Fusion ──────────────────────────────────────────
        self.run_manager.start_stage(run_id, "evidence_fusion")
        fusion = {
            "run_id": run_id,
            "valid_evidence_count": sum(1 for e in all_evidence if e.get("validation_status") == "valid"),
            "uncertain_evidence_count": sum(1 for e in all_evidence if e.get("validation_status") == "uncertain"),
            "customer_intelligence_confidence": ci.confidence_label,
            "competitor_count": len(competitors),
            "confirmed_competitor_count": sum(1 for c in competitors if vars(c).get("confirmation_status") == "confirmed") if competitors else 0,
            "patterns": [p.pattern_id for p in patterns],
        }
        self.run_manager.save_artifact(run_id, "evidence_fusion.json", fusion)
        self.run_manager.complete_stage(run_id, "evidence_fusion", "Evidence fusion complete")

        # ── Phase 11: Opportunity Detection ───────────────────────────────────
        self.run_manager.start_stage(run_id, "opportunity_detection")
        opp_engine = OpportunityEngine()
        opportunities = opp_engine.detect(
            run_id, dna, ci_dict, competitors_dict, all_evidence, [vars(p) for p in patterns]
        )
        opps_dict = [vars(o) for o in opportunities]
        self.run_manager.save_artifact(run_id, "market_opportunities.json", opps_dict)
        self.run_manager.complete_stage(run_id, "opportunity_detection",
                                        f"Detected {len(opportunities)} opportunities")

        # ── Phase 12: RAG Retrieval ────────────────────────────────────────────
        self.run_manager.start_stage(run_id, "rag_retrieval")
        rag_service = MarketingRAGService()
        rag_contexts = {}
        strategy_categories = ["positioning", "differentiation", "pricing", "customer_experience", "channels", "targeting"]
        for cat in strategy_categories:
            ctx = rag_service.retrieve_for_strategy(cat)
            rag_contexts[cat] = ctx

        rag_summary = {cat: {
            "knowledge_base_available": ctx.knowledge_base_available,
            "chunks_retrieved": len(ctx.chunks),
            "chunks": [{"doc": c.document_name, "page": c.page_number,
                        "similarity": c.similarity, "text": c.text[:300]}
                       for c in ctx.chunks]
        } for cat, ctx in rag_contexts.items()}
        self.run_manager.save_artifact(run_id, "rag_context.json", rag_summary)

        if not any(ctx.knowledge_base_available for ctx in rag_contexts.values()):
            self.run_manager.skip_stage(run_id, "rag_retrieval",
                                        "Knowledge base not available. Ingest a marketing PDF first.")
            warnings.append("Marketing knowledge base not available. RAG skipped.")
        else:
            self.run_manager.complete_stage(run_id, "rag_retrieval", "RAG retrieval complete")

        # ── Phase 13: Strategy Generation ─────────────────────────────────────
        self.run_manager.start_stage(run_id, "strategy_generation")
        strategy_engine = StrategyEngine()
        recommendations = strategy_engine.generate_recommendations(
            run_id, dna, ci_dict, competitors_dict, all_evidence, opps_dict, rag_contexts
        )
        self.run_manager.complete_stage(run_id, "strategy_generation",
                                        f"Generated {len(recommendations)} recommendations")

        # ── Phase 14: Strategy Validation ─────────────────────────────────────
        self.run_manager.start_stage(run_id, "strategy_validation")
        all_ev_ids = {e.get("id", "") for e in all_evidence}
        strategy_validator = StrategyValidator()
        recommendations = strategy_validator.validate_batch(recommendations, all_ev_ids)

        approved_count = sum(1 for r in recommendations if r.validation_status == "approved")
        self.run_manager.update_run_counts(run_id, recommendation_count=approved_count)
        self.run_manager.complete_stage(run_id, "strategy_validation",
                                        f"{approved_count} recommendations approved")

        # ── Phase 15: Groq Explanation ─────────────────────────────────────────
        self.run_manager.start_stage(run_id, "groq_explanation")
        explainer = GroqExplainer()
        for rec in recommendations:
            if rec.validation_status == "approved":
                ev_samples = [
                    e.get("claim", "") for e in all_evidence
                    if e.get("id") in rec.supporting_evidence_ids
                ]
                rec.groq_explanation = explainer.explain_recommendation(rec, ev_samples, dna=dna)

        if not settings.groq_available:
            self.run_manager.skip_stage(run_id, "groq_explanation",
                                        "GROQ_API_KEY not set. Using deterministic explanations.")
            warnings.append("Groq explanations skipped: GROQ_API_KEY not configured.")
        else:
            self.run_manager.complete_stage(run_id, "groq_explanation", "Explanations generated")

        # ── Save final strategy ────────────────────────────────────────────────
        strategy_output = [vars(r) for r in recommendations]
        self.run_manager.save_artifact(run_id, "strategy.json", strategy_output)

        # ── Run summary ────────────────────────────────────────────────────────
        summary = {
            "run_id": run_id,
            "query_count": len(queries),
            "search_result_count": len(all_search_results),
            "source_count": len(ranked_sources),
            "fetched_source_count": fetched_count,
            "evidence_count": len(all_evidence),
            "competitor_count": len(competitors),
            "opportunity_count": len(opportunities),
            "recommendation_count": approved_count,
            "warnings": warnings,
            "has_warnings": bool(warnings),
        }
        self.run_manager.save_artifact(run_id, "run_summary.json", summary)
        logger.info("Pipeline complete for run %s: %s", run_id, summary)
        return summary

    def _get_search_provider(self):
        """Return the injectable search provider or create TavilySearchProvider if key is available."""
        if self._search_provider is not None:
            return self._search_provider
        if settings.tavily_available:
            try:
                return TavilySearchProvider(settings.require_tavily())
            except Exception as exc:
                logger.error("Failed to create Tavily provider: %s", exc)
                return None
        return None
