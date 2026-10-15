"""Run isolation tests: two businesses must NEVER share artifacts or data."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from app.schemas.analysis import SearchResult
from app.services.research.search_provider import FakeSearchProvider
from app.services.run_manager import RunManager
from app.models.business import Business


def _make_business(db, name: str, location: str) -> Business:
    b = Business(
        name=name, industry="cafe", location=location,
        target_customer="students", products_services="coffee",
        primary_goal="grow",
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return b


def _make_result(query: str, url: str, run_id: str, content: str) -> SearchResult:
    return SearchResult(
        result_id=f"r-{url}",
        run_id=run_id,
        query_id="q1",
        search_query=query,
        title=f"Result for {query}",
        url=url,
        content=content,
        engine="fake",
        discovered_at=datetime.now(timezone.utc),
    )


class TestRunIsolation:

    def test_two_runs_have_distinct_ids(self, db_session, sample_dna, sample_dna_b):
        b1 = _make_business(db_session, "Cafe Aroma", "Pune")
        b2 = _make_business(db_session, "Sparkle Salon", "Mumbai")

        rm = RunManager(db_session)
        run1 = rm.create_run(b1)
        run2 = rm.create_run(b2)

        assert run1.id != run2.id
        assert run1.business_id != run2.business_id

    def test_run1_artifact_not_accessible_from_run2(self, db_session):
        b1 = _make_business(db_session, "Cafe Aroma", "Pune")
        b2 = _make_business(db_session, "Sparkle Salon", "Mumbai")
        rm = RunManager(db_session)

        run1 = rm.create_run(b1)
        run2 = rm.create_run(b2)

        # Save artifact under run1
        rm.save_artifact(run1.id, "evidence/all_evidence.json", [{"claim": "Run1 evidence"}])

        # Load from run2 path – should NOT find run1 data
        data_from_run2 = rm.load_artifact(run2.id, "evidence/all_evidence.json")
        assert data_from_run2 is None, "Run2 should not see Run1 artifacts"

    def test_run_dna_snapshot_is_frozen(self, db_session):
        b1 = _make_business(db_session, "Cafe Aroma", "Pune")
        rm = RunManager(db_session)
        run1 = rm.create_run(b1)

        original_snapshot = run1.business_dna_snapshot

        # Simulate business name change after run created
        b1.name = "Completely Different Name"
        db_session.commit()

        # Run snapshot must remain unchanged
        run_reloaded = rm.get_run(run1.id)
        assert run_reloaded.business_dna_snapshot == original_snapshot

    def test_stage_status_isolated_per_run(self, db_session):
        b1 = _make_business(db_session, "Cafe Aroma", "Pune")
        b2 = _make_business(db_session, "Sparkle Salon", "Mumbai")
        rm = RunManager(db_session)

        run1 = rm.create_run(b1)
        run2 = rm.create_run(b2)

        # Complete a stage in run1
        rm.complete_stage(run1.id, "query_generation", "Done")

        # run2's same stage must still be pending
        stage2 = rm._get_stage(run2.id, "query_generation")
        assert stage2.status == "pending", "Run2 stage must not be affected by Run1 stage"

    def test_failed_run_not_reported_as_completed(self, db_session):
        b1 = _make_business(db_session, "Cafe Aroma", "Pune")
        rm = RunManager(db_session)
        run1 = rm.create_run(b1)

        rm.update_run_status(run1.id, "failed", error_message="Pipeline error")
        run_reloaded = rm.get_run(run1.id)
        assert run_reloaded.status == "failed"
        assert run_reloaded.status != "completed"

    def test_run_artifact_dir_is_unique(self, db_session):
        b1 = _make_business(db_session, "Cafe Aroma", "Pune")
        rm = RunManager(db_session)

        run1 = rm.create_run(b1)
        run2 = rm.create_run(b1)  # Same business, different runs

        assert run1.artifact_dir != run2.artifact_dir, "Each run must have a unique artifact directory"

    def test_get_runs_for_business_returns_only_that_business(self, db_session):
        b1 = _make_business(db_session, "Cafe Aroma", "Pune")
        b2 = _make_business(db_session, "Sparkle Salon", "Mumbai")
        rm = RunManager(db_session)

        rm.create_run(b1)
        rm.create_run(b1)
        rm.create_run(b2)

        runs_b1 = rm.get_runs_for_business(b1.id)
        runs_b2 = rm.get_runs_for_business(b2.id)

        assert len(runs_b1) == 2
        assert len(runs_b2) == 1
        assert all(r.business_id == b1.id for r in runs_b1)
        assert all(r.business_id == b2.id for r in runs_b2)
