"""
RAG (Retrieval-Augmented Generation) service for marketing theory retrieval.
Uses FAISS L2 index with correct distance-to-similarity conversion.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

# L2 distance → similarity: sim = 1 / (1 + dist)
# A distance of 0 → similarity 1.0 (identical)
# A distance of 1 → similarity 0.5
# We filter on similarity >= rag_similarity_threshold (default 0.30)


def _l2_to_similarity(distance: float) -> float:
    """Convert L2 distance to similarity score in [0, 1]. NOT a percentage."""
    return 1.0 / (1.0 + float(distance))


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_name: str
    page_number: int
    text: str
    similarity: float  # In [0, 1]; higher = more relevant
    l2_distance: float  # Raw FAISS distance for diagnostics


@dataclass
class RAGContext:
    query: str
    chunks: List[RetrievedChunk] = field(default_factory=list)
    total_retrieved: int = 0
    total_after_threshold: int = 0
    knowledge_base_available: bool = False


class MarketingRAGService:
    """
    Retrieves relevant marketing theory chunks via FAISS nearest-neighbor search.
    Uses L2 distance correctly – does NOT treat raw distance as a similarity score.
    Deduplicates by chunk_id.
    Citations always reference actual document + page.
    """

    def __init__(self, kb_path: Optional[str] = None):
        self.kb_path = Path(kb_path or settings.knowledge_base_path)
        self._index = None
        self._chunks: List[dict] = []
        self._model = None
        self._loaded = False

    def _load(self) -> bool:
        """Lazily load the FAISS index and chunks. Returns True if successful."""
        if self._loaded:
            return True

        index_path = self.kb_path / "faiss.index"
        chunks_path = self.kb_path / "chunks.json"

        if not index_path.exists() or not chunks_path.exists():
            logger.warning("Knowledge base not available. Skipping RAG.")
            return False

        try:
            import faiss
            from sentence_transformers import SentenceTransformer

            self._index = faiss.read_index(str(index_path))
            with open(chunks_path, "r", encoding="utf-8") as f:
                self._chunks = json.load(f)

            self._model = SentenceTransformer(settings.embedding_model)
            self._loaded = True
            logger.info("RAG: Loaded %d chunks from knowledge base", len(self._chunks))
            return True
        except Exception as exc:
            logger.error("Failed to load knowledge base: %s", exc)
            return False

    def retrieve(self, query: str, top_k: Optional[int] = None) -> RAGContext:
        """
        Retrieve the top-k most relevant chunks for a query.
        Applies similarity threshold after distance conversion.
        Returns RAGContext with provenance-traced chunks.
        """
        k = top_k or settings.rag_top_k
        ctx = RAGContext(query=query)

        if not self._load():
            ctx.knowledge_base_available = False
            return ctx

        ctx.knowledge_base_available = True

        try:
            import numpy as np
            query_emb = self._model.encode([query], show_progress_bar=False).astype("float32")
            distances, indices = self._index.search(query_emb, k * 3)  # Over-fetch before filtering

            retrieved: List[RetrievedChunk] = []
            seen_ids: set[str] = set()

            for dist, idx in zip(distances[0], indices[0]):
                if idx < 0 or idx >= len(self._chunks):
                    continue
                chunk = self._chunks[idx]
                chunk_id = chunk.get("chunk_id", str(idx))

                if chunk_id in seen_ids:
                    continue
                seen_ids.add(chunk_id)

                similarity = _l2_to_similarity(float(dist))
                if similarity < settings.rag_similarity_threshold:
                    continue

                retrieved.append(RetrievedChunk(
                    chunk_id=chunk_id,
                    document_name=chunk.get("document_name", "Unknown"),
                    page_number=chunk.get("page_number", 0),
                    text=chunk.get("text", ""),
                    similarity=round(similarity, 4),
                    l2_distance=round(float(dist), 4),
                ))

            ctx.total_retrieved = len(indices[0])
            ctx.total_after_threshold = len(retrieved)
            ctx.chunks = sorted(retrieved, key=lambda c: c.similarity, reverse=True)[:k]

            logger.info(
                "RAG: query=%r → %d retrieved, %d after threshold, %d returned",
                query[:60], ctx.total_retrieved, ctx.total_after_threshold, len(ctx.chunks)
            )
        except Exception as exc:
            logger.error("RAG retrieval error: %s", exc)

        return ctx

    def retrieve_for_strategy(self, category: str) -> RAGContext:
        """
        Retrieve theory for a specific strategy category.
        Maps categories to marketing concept queries.
        """
        CATEGORY_QUERIES = {
            "positioning": "brand positioning differentiation target market",
            "targeting": "market segmentation target customer selection",
            "differentiation": "competitive differentiation unique value proposition",
            "pricing": "pricing strategy price value perception",
            "customer_experience": "customer satisfaction service quality retention",
            "channels": "distribution channels marketing mix promotion",
        }
        query = CATEGORY_QUERIES.get(category, f"marketing strategy {category}")
        return self.retrieve(query)
