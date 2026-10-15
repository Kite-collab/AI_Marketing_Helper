"""Run management and analysis pipeline API routes."""
from __future__ import annotations

import logging
import threading
from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.business import Business
from app.models.run import Run
from app.schemas.run import RunResponse, RunStartResponse, RunListItem
from app.services.run_manager import RunManager
from app.services.pipeline import AnalysisPipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/runs", tags=["runs"])


def _run_pipeline_background(run_id: str):
    """Execute pipeline in a background thread with its own DB session."""
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
        pipeline = AnalysisPipeline(db)
        pipeline.run(run_id)
    except Exception as exc:
        logger.error("Background pipeline error for run %s: %s", run_id, exc)
    finally:
        db.close()


@router.post("/{business_id}/start", response_model=RunStartResponse, status_code=202)
def start_analysis(
    business_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")

    run_manager = RunManager(db)
    run = run_manager.create_run(business)

    # Launch pipeline in background thread
    thread = threading.Thread(
        target=_run_pipeline_background,
        args=(run.id,),
        daemon=True,
    )
    thread.start()

    return RunStartResponse(
        run_id=run.id,
        status="queued",
        message=f"Analysis started for '{business.name}'. Poll /runs/{run.id}/status for updates.",
    )


@router.get("/all", response_model=List[RunListItem])
def list_all_runs(db: Session = Depends(get_db)):
    runs = db.query(Run).order_by(Run.created_at.desc()).limit(50).all()
    result = []
    for run in runs:
        business = db.query(Business).filter(Business.id == run.business_id).first()
        result.append(RunListItem(
            id=run.id,
            business_id=run.business_id,
            business_name=business.name if business else "Unknown",
            status=run.status,
            evidence_count=run.evidence_count,
            recommendation_count=run.recommendation_count,
            created_at=run.created_at,
            completed_at=run.completed_at,
        ))
    return result


@router.get("/{run_id}/status", response_model=RunResponse)
def get_run_status(run_id: str, db: Session = Depends(get_db)):
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.get("/{run_id}/summary")
def get_run_summary(run_id: str, db: Session = Depends(get_db)):
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    run_manager = RunManager(db)
    summary = run_manager.load_artifact(run_id, "run_summary.json")
    if summary is None:
        return {"run_id": run_id, "status": run.status, "message": "Summary not yet available."}
    return summary


@router.get("/{run_id}/customer-intelligence")
def get_customer_intelligence(run_id: str, db: Session = Depends(get_db)):
    _require_run(run_id, db)
    run_manager = RunManager(db)
    data = run_manager.load_artifact(run_id, "customer_intelligence.json")
    if data is None:
        return {"run_id": run_id, "message": "Customer intelligence not yet available.", "confidence_label": "insufficient"}
    return data


@router.get("/{run_id}/competitors")
def get_competitors(run_id: str, db: Session = Depends(get_db)):
    _require_run(run_id, db)
    run_manager = RunManager(db)
    data = run_manager.load_artifact(run_id, "competitor_analysis.json")
    if data is None:
        return []
    return data


@router.get("/{run_id}/opportunities")
def get_opportunities(run_id: str, db: Session = Depends(get_db)):
    _require_run(run_id, db)
    run_manager = RunManager(db)
    data = run_manager.load_artifact(run_id, "market_opportunities.json")
    if data is None:
        return []
    return data


@router.get("/{run_id}/recommendations")
def get_recommendations(run_id: str, db: Session = Depends(get_db)):
    _require_run(run_id, db)
    run_manager = RunManager(db)
    data = run_manager.load_artifact(run_id, "strategy.json")
    if data is None:
        return []
    # Only return approved recommendations on primary endpoint
    approved = [r for r in data if r.get("validation_status") == "approved"]
    return approved


@router.get("/{run_id}/recommendations/all")
def get_all_recommendations(run_id: str, db: Session = Depends(get_db)):
    """Returns all recommendations including rejected, for debugging."""
    _require_run(run_id, db)
    run_manager = RunManager(db)
    data = run_manager.load_artifact(run_id, "strategy.json")
    return data or []


@router.get("/{run_id}/evidence")
def get_evidence(run_id: str, db: Session = Depends(get_db)):
    _require_run(run_id, db)
    run_manager = RunManager(db)
    data = run_manager.load_artifact(run_id, "evidence/all_evidence.json")
    if data is None:
        return []
    return data


@router.get("/{run_id}/sources")
def get_sources(run_id: str, db: Session = Depends(get_db)):
    _require_run(run_id, db)
    run_manager = RunManager(db)
    data = run_manager.load_artifact(run_id, "sources/ranked.json")
    if data is None:
        return []
    # Strip full page content from API response
    return [{k: v for k, v in s.items() if k != "fetched_content"} for s in data]


@router.get("/business/{business_id}", response_model=List[RunListItem])
def get_runs_for_business(business_id: str, db: Session = Depends(get_db)):
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    runs = db.query(Run).filter(Run.business_id == business_id).order_by(Run.created_at.desc()).all()
    return [RunListItem(
        id=r.id,
        business_id=r.business_id,
        business_name=business.name,
        status=r.status,
        evidence_count=r.evidence_count,
        recommendation_count=r.recommendation_count,
        created_at=r.created_at,
        completed_at=r.completed_at,
    ) for r in runs]


def _require_run(run_id: str, db: Session) -> Run:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
