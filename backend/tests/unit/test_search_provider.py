"""Unit tests for search provider: normalization, error handling, and FakeProvider."""
from __future__ import annotations

import pytest
from datetime import datetime, timezone

from app.services.research.search_provider import (
    FakeSearchProvider, TavilySearchProvider, SearchProviderError,
)
from app.schemas.analysis import SearchResult


def _make_result(query: str = "test query", url: str = "https://example.com") -> SearchResult:
    return SearchResult(
        result_id="r1",
        run_id="run1",
        query_id="q1",
        search_query=query,
        title="Test Title",
        url=url,
        content="Some content here",
        engine="fake",
        discovered_at=datetime.now(timezone.utc),
    )


class TestFakeSearchProvider:

    def test_returns_configured_results(self):
        query = "cafe Pune"
        results = [_make_result(query)]
        provider = FakeSearchProvider(results_by_query={query: results})
        returned = provider.search(query, "run1", "q1")
        assert len(returned) == 1
        assert returned[0].search_query == query

    def test_returns_empty_for_unknown_query(self):
        provider = FakeSearchProvider()
        returned = provider.search("unknown query", "run1", "q1")
        assert returned == []

    def test_respects_max_results(self):
        query = "test"
        results = [_make_result(query, f"https://site{i}.com") for i in range(10)]
        provider = FakeSearchProvider(results_by_query={query: results})
        returned = provider.search(query, "run1", "q1", max_results=3)
        assert len(returned) == 3

    def test_provider_name(self):
        provider = FakeSearchProvider()
        assert provider.name() == "fake"

    def test_no_network_call(self, monkeypatch):
        """FakeSearchProvider must never import or call Tavily."""
        import sys
        original = sys.modules.copy()
        provider = FakeSearchProvider()
        provider.search("any", "run1", "q1")
        # No tavily import should have occurred
        assert "tavily" not in sys.modules or "tavily" in original


class TestTavilyProviderInit:

    def test_empty_key_raises_auth_error(self):
        with pytest.raises(SearchProviderError) as exc_info:
            TavilySearchProvider(api_key="")
        assert exc_info.value.is_auth_error is True

    def test_none_key_raises_auth_error(self):
        with pytest.raises((SearchProviderError, TypeError)):
            TavilySearchProvider(api_key=None)


class TestSearchResultNormalization:

    def test_result_has_required_fields(self):
        r = _make_result()
        assert r.result_id
        assert r.run_id
        assert r.query_id
        assert r.search_query
        assert r.url
        assert r.engine
        assert r.discovered_at

    def test_content_can_be_none(self):
        r = SearchResult(
            result_id="r1", run_id="run1", query_id="q1",
            search_query="q", url="https://x.com",
            content=None, engine="fake",
            discovered_at=datetime.now(timezone.utc),
        )
        assert r.content is None
