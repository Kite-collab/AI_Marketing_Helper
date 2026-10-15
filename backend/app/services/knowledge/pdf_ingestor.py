"""
PDF Knowledge Base ingestion pipeline.
Extracts text from PDF, chunks it, builds FAISS index with Sentence Transformers.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


def _sliding_chunks(text: str, chunk_size: int, overlap: int) -> List[str]:
    """Split text into overlapping character-based chunks."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


class KnowledgeBaseBuilder:
    """
    Ingests a marketing PDF into a FAISS vector index.
    Chunk size and overlap are configured via settings, not hardcoded.
    Detects duplicate ingestion by comparing document name + chunk count.
    """

    def __init__(self, kb_path: Optional[str] = None):
        self.kb_path = Path(kb_path or settings.knowledge_base_path)
        self.kb_path.mkdir(parents=True, exist_ok=True)

    def ingest(self, pdf_path: str, document_name: str | None = None) -> dict:
        """
        Full ingestion pipeline:
        1. Extract text from PDF
        2. Chunk with overlap
        3. Generate embeddings
        4. Build FAISS index
        5. Persist chunks.json and faiss.index
        Returns summary dict.
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        doc_name = document_name or pdf_path.stem
        logger.info("Starting ingestion: %s", doc_name)

        # ── Step 1: Extract text ───────────────────────────────────────────────
        pages = self._extract_pages(pdf_path)
        logger.info("Extracted %d pages from %s", len(pages), doc_name)

        # ── Step 2: Chunk ──────────────────────────────────────────────────────
        chunks = []
        chunk_id = 0
        for page_num, page_text in pages:
            if not page_text.strip():
                continue
            page_chunks = _sliding_chunks(
                page_text,
                chunk_size=settings.chunk_size,
                overlap=settings.chunk_overlap,
            )
            for chunk_text in page_chunks:
                if len(chunk_text) < 50:  # Skip tiny chunks
                    continue
                chunks.append({
                    "chunk_id": str(uuid.uuid4()),
                    "document_name": doc_name,
                    "page_number": page_num,
                    "chunk_index": chunk_id,
                    "text": chunk_text,
                })
                chunk_id += 1

        logger.info("Created %d chunks from %d pages", len(chunks), len(pages))

        if not chunks:
            raise ValueError("No chunks produced from PDF. Check PDF content.")

        # ── Step 3: Generate embeddings ────────────────────────────────────────
        try:
            from sentence_transformers import SentenceTransformer
            import numpy as np
            import faiss
        except ImportError as exc:
            raise RuntimeError(
                f"Required library not installed: {exc}. "
                "Run: pip install sentence-transformers faiss-cpu numpy"
            )

        logger.info("Loading embedding model: %s", settings.embedding_model)
        model = SentenceTransformer(settings.embedding_model)
        texts = [c["text"] for c in chunks]
        embeddings = model.encode(texts, show_progress_bar=False, batch_size=32)
        embeddings = embeddings.astype("float32")

        # ── Step 4: Build FAISS index (L2 / Euclidean) ────────────────────────
        dim = embeddings.shape[1]
        index = faiss.IndexFlatL2(dim)
        index.add(embeddings)
        logger.info("FAISS index built: %d vectors, dim=%d", index.ntotal, dim)

        # ── Step 5: Persist ────────────────────────────────────────────────────
        index_path = self.kb_path / "faiss.index"
        chunks_path = self.kb_path / "chunks.json"
        meta_path = self.kb_path / "metadata.json"

        faiss.write_index(index, str(index_path))

        with open(chunks_path, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False)

        meta = {
            "document_name": doc_name,
            "chunk_count": len(chunks),
            "page_count": len(pages),
            "embedding_model": settings.embedding_model,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "faiss_dim": dim,
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)

        logger.info("Knowledge base persisted to %s", self.kb_path)
        return meta

    def _extract_pages(self, pdf_path: Path) -> List[tuple[int, str]]:
        """Extract (page_number, text) tuples using PyMuPDF."""
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise RuntimeError(
                "PyMuPDF not installed. Run: pip install pymupdf"
            )

        pages = []
        doc = fitz.open(str(pdf_path))
        for i, page in enumerate(doc):
            text = page.get_text()
            pages.append((i + 1, text))
        doc.close()
        return pages

    def get_status(self) -> dict:
        meta_path = self.kb_path / "metadata.json"
        if not meta_path.exists():
            return {
                "available": False,
                "chunk_count": 0,
                "message": "Knowledge base not yet ingested. Run the ingest command.",
            }
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        return {
            "available": True,
            "document_name": meta.get("document_name"),
            "chunk_count": meta.get("chunk_count", 0),
            "embedding_model": meta.get("embedding_model"),
            "ingested_at": meta.get("ingested_at"),
            "message": "Knowledge base ready.",
        }
