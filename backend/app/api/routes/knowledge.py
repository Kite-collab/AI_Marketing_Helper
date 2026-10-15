"""Knowledge base management API routes."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.services.knowledge import KnowledgeBaseBuilder

router = APIRouter(prefix="/knowledge-base", tags=["knowledge-base"])


@router.get("/status")
def get_kb_status():
    builder = KnowledgeBaseBuilder()
    return builder.get_status()


@router.post("/ingest")
async def ingest_pdf(file: UploadFile = File(...)):
    """
    Upload and ingest a PDF into the marketing knowledge base.
    Accepts multipart/form-data with a 'file' field.
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    # Save upload to data/uploads/
    upload_dir = Path("./data/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    upload_path = upload_dir / file.filename

    content = await file.read()
    with open(upload_path, "wb") as f:
        f.write(content)

    try:
        builder = KnowledgeBaseBuilder()
        meta = builder.ingest(str(upload_path), document_name=Path(file.filename).stem)
        return {"success": True, "message": "Knowledge base ingested successfully.", **meta}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}")


@router.post("/ingest-path")
def ingest_from_path(pdf_path: str, document_name: str | None = None):
    """
    Ingest a PDF from a filesystem path (for CLI/admin use).
    """
    if not Path(pdf_path).exists():
        raise HTTPException(status_code=400, detail=f"File not found: {pdf_path}")
    try:
        builder = KnowledgeBaseBuilder()
        meta = builder.ingest(pdf_path, document_name=document_name)
        return {"success": True, **meta}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}")
