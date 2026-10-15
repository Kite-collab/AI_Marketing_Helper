"""Run management service: create, update, query, and isolate analysis runs."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.run import Run, RunStage
from app.models.business import Business
from app.schemas.business import BusinessDNA

logger = logging.getLogger(__name__)

VALID_RUN_STATUSES = {"queued", "running", "completed", "completed_with_warnings", "failed", "cancelled"}
VALID_STAGE_STATUSES = {"pending", "running", "completed", "failed", "skipped"}

PIPELINE_STAGES = [
    "query_generation",
    "web_search",
    "source_classification",
    "source_ranking",
    "page_fetching",
    "evidence_extraction",
    "evidence_validation",
    "customer_intelligence",
    "competitor_discovery",
    "evidence_fusion",
    "opportunity_detection",
    "rag_retrieval",
    "strategy_generation",
    "strategy_validation",
    "groq_explanation",
]


class RunManager:
    """Service for creating and managing analysis runs with full isolation."""

    def __init__(self, db: Session):
        self.db = db

    def create_run(self, business: Business) -> Run:
        """Create a new run for a business, snapshot the DNA, create artifact dir."""
        run_id = str(uuid.uuid4())

        # Build BusinessDNA snapshot
        dna = BusinessDNA.model_validate(business, from_attributes=True)
        dna_snapshot = dna.model_dump_json()

        # Create artifact directory scoped to this run
        artifact_dir = Path(f"./data/runs/{run_id}")
        artifact_dir.mkdir(parents=True, exist_ok=True)
        (artifact_dir / "discovery").mkdir(exist_ok=True)
        (artifact_dir / "sources").mkdir(exist_ok=True)
        (artifact_dir / "evidence").mkdir(exist_ok=True)
        (artifact_dir / "logs").mkdir(exist_ok=True)

        run = Run(
            id=run_id,
            business_id=business.id,
            status="queued",
            business_dna_snapshot=dna_snapshot,
            artifact_dir=str(artifact_dir),
        )
        self.db.add(run)

        # Create stage records
        for stage_name in PIPELINE_STAGES:
            stage = RunStage(run_id=run_id, stage_name=stage_name, status="pending")
            self.db.add(stage)

        # Write initial DNA snapshot to artifact dir
        with open(artifact_dir / "business_dna.json", "w", encoding="utf-8") as f:
            f.write(dna_snapshot)

        self.db.commit()
        self.db.refresh(run)
        logger.info("Created run %s for business %s (%s)", run_id, business.id, business.name)
        return run

    def get_run(self, run_id: str) -> Run | None:
        return self.db.query(Run).filter(Run.id == run_id).first()

    def get_runs_for_business(self, business_id: str) -> list[Run]:
        return (
            self.db.query(Run)
            .filter(Run.business_id == business_id)
            .order_by(Run.created_at.desc())
            .all()
        )

    def get_all_runs(self) -> list[Run]:
        return self.db.query(Run).order_by(Run.created_at.desc()).all()

    def update_run_status(self, run_id: str, status: str, error_message: str | None = None) -> None:
        if status not in VALID_RUN_STATUSES:
            raise ValueError(f"Invalid run status: {status!r}")
        run = self.db.query(Run).filter(Run.id == run_id).first()
        if not run:
            raise ValueError(f"Run {run_id!r} not found.")
        run.status = status
        if error_message:
            run.error_message = error_message
        if status in ("completed", "completed_with_warnings", "failed", "cancelled"):
            run.completed_at = datetime.utcnow()
        self.db.commit()
        logger.info("Run %s status -> %s", run_id, status)

    def update_run_counts(self, run_id: str, **counts) -> None:
        run = self.db.query(Run).filter(Run.id == run_id).first()
        if not run:
            return
        for key, value in counts.items():
            if hasattr(run, key):
                setattr(run, key, value)
        self.db.commit()

    def start_stage(self, run_id: str, stage_name: str) -> None:
        stage = self._get_stage(run_id, stage_name)
        if stage:
            stage.status = "running"
            stage.started_at = datetime.utcnow()
            self.db.commit()
            logger.info("Stage %s/%s -> running", run_id, stage_name)

    def complete_stage(self, run_id: str, stage_name: str, message: str | None = None) -> None:
        stage = self._get_stage(run_id, stage_name)
        if stage:
            stage.status = "completed"
            stage.progress_pct = 100.0
            stage.completed_at = datetime.utcnow()
            if stage.started_at:
                try:
                    # Both should be naive UTC; guard against any tz mismatch
                    s = stage.started_at.replace(tzinfo=None)
                    e = stage.completed_at.replace(tzinfo=None)
                    stage.duration_seconds = (e - s).total_seconds()
                except Exception:
                    stage.duration_seconds = 0.0
            if message:
                stage.message = message
            self.db.commit()
            logger.info("Stage %s/%s -> completed (%.1fs)", run_id, stage_name,
                        stage.duration_seconds or 0)

    def fail_stage(self, run_id: str, stage_name: str, error: str) -> None:
        stage = self._get_stage(run_id, stage_name)
        if stage:
            stage.status = "failed"
            stage.error_detail = error
            stage.completed_at = datetime.utcnow()
            self.db.commit()
            logger.error("Stage %s/%s -> failed: %s", run_id, stage_name, error)

    def skip_stage(self, run_id: str, stage_name: str, reason: str) -> None:
        stage = self._get_stage(run_id, stage_name)
        if stage:
            stage.status = "skipped"
            stage.message = reason
            self.db.commit()

    def _get_stage(self, run_id: str, stage_name: str) -> RunStage | None:
        return (
            self.db.query(RunStage)
            .filter(RunStage.run_id == run_id, RunStage.stage_name == stage_name)
            .first()
        )

    def get_artifact_path(self, run_id: str, *parts: str) -> Path:
        """Return an absolute-like path for a run artifact. Raises if run not found."""
        run = self.get_run(run_id)
        if not run or not run.artifact_dir:
            raise ValueError(f"No artifact directory for run {run_id!r}")
        return Path(run.artifact_dir) / Path(*parts)

    def save_artifact(self, run_id: str, relative_path: str, data) -> Path:
        """Serialize `data` to JSON and save under the run's artifact directory."""
        target = self.get_artifact_path(run_id, relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            if isinstance(data, str):
                f.write(data)
            else:
                json.dump(data, f, indent=2, default=str)
        return target

    def load_artifact(self, run_id: str, relative_path: str) -> dict | list | None:
        """Load a JSON artifact. Returns None if the file does not exist."""
        try:
            target = self.get_artifact_path(run_id, relative_path)
            if not target.exists():
                return None
            with open(target, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.warning("Failed to load artifact %s/%s: %s", run_id, relative_path, exc)
            return None
