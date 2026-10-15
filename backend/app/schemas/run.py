"""Pydantic schemas for Runs and RunStages."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class RunStageResponse(BaseModel):
    id: str
    stage_name: str
    status: str
    progress_pct: float
    message: Optional[str] = None
    error_detail: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None

    class Config:
        from_attributes = True


class RunResponse(BaseModel):
    id: str
    business_id: str
    status: str
    query_count: int
    search_result_count: int
    source_count: int
    fetched_source_count: int
    evidence_count: int
    recommendation_count: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    stages: List[RunStageResponse] = []

    class Config:
        from_attributes = True


class RunStartResponse(BaseModel):
    run_id: str
    status: str
    message: str


class RunListItem(BaseModel):
    id: str
    business_id: str
    business_name: str
    status: str
    evidence_count: int
    recommendation_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True
