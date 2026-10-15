"""
Web search provider abstraction.
All downstream code imports from this module, never from tavily directly.
"""
from __future__ import annotations

import logging
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import List

from app.schemas.analysis import SearchResult

logger = logging.getLogger(__name__)


class WebSearchProvider(ABC):
    """Abstract search provider interface."""

    @abstractmethod
    def search(self, query: str, run_id: str, query_id: str, max_results: int = 5) -> List[SearchResult]:
        """
        Execute a search and return normalized results.
        Must never raise on empty results – return [].
        Must raise SearchProviderError on fatal errors.
        """
        ...

    @abstractmethod
    def name(self) -> str:
        """Human-readable provider name."""
        ...


class SearchProviderError(Exception):
    """Raised by providers on unrecoverable errors (auth failure, etc.)."""
    def __init__(self, message: str, is_auth_error: bool = False, is_rate_limit: bool = False):
        super().__init__(message)
        self.is_auth_error = is_auth_error
        self.is_rate_limit = is_rate_limit


class TavilySearchProvider(WebSearchProvider):
    """
    Tavily Search API provider.
    - Reads key from settings (never from env directly)
    - Retries transient errors up to MAX_RETRIES times
    - Does NOT retry auth errors
    - Normalizes results into SearchResult schema
    """

    MAX_RETRIES = 2
    TIMEOUT_SECONDS = 20

    def __init__(self, api_key: str):
        if not api_key:
            raise SearchProviderError(
                "Tavily API key is empty. Set TAVILY_API_KEY in backend/.env",
                is_auth_error=True,
            )
        self._api_key = api_key

    def name(self) -> str:
        return "tavily"

    def search(self, query: str, run_id: str, query_id: str, max_results: int = 5) -> List[SearchResult]:
        import time
        last_exc = None
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                return self._do_search(query, run_id, query_id, max_results)
            except SearchProviderError as exc:
                if exc.is_auth_error:
                    raise  # Never retry auth errors
                last_exc = exc
                if exc.is_rate_limit and attempt < self.MAX_RETRIES:
                    wait = 2 ** attempt
                    logger.warning("Tavily rate limit hit; waiting %ds (attempt %d)", wait, attempt + 1)
                    time.sleep(wait)
                elif attempt < self.MAX_RETRIES:
                    logger.warning("Tavily transient error; retrying (attempt %d): %s", attempt + 1, exc)
                    time.sleep(1)
                else:
                    raise

        raise last_exc or SearchProviderError("Tavily search failed after retries.")

    def _do_search(self, query: str, run_id: str, query_id: str, max_results: int) -> List[SearchResult]:
        try:
            from tavily import TavilyClient
        except ImportError as exc:
            raise SearchProviderError(f"tavily-python package not installed: {exc}")

        client = TavilyClient(api_key=self._api_key)
        try:
            response = client.search(
                query=query,
                max_results=max_results,
                search_depth="basic",
                include_answer=False,
            )
        except Exception as exc:
            msg = str(exc).lower()
            if "unauthorized" in msg or "invalid api key" in msg or "401" in msg:
                raise SearchProviderError(
                    "Tavily authentication failed. Check TAVILY_API_KEY.",
                    is_auth_error=True,
                )
            if "rate" in msg or "429" in msg:
                raise SearchProviderError("Tavily rate limit reached.", is_rate_limit=True)
            raise SearchProviderError(f"Tavily request failed: {exc}")

        results: List[SearchResult] = []
        raw_results = response.get("results", [])
        now = datetime.now(timezone.utc)

        for item in raw_results[:max_results]:
            url = item.get("url", "")
            if not url:
                continue
            content = item.get("content", "") or item.get("raw_content", "") or ""
            results.append(SearchResult(
                result_id=str(uuid.uuid4()),
                run_id=run_id,
                query_id=query_id,
                search_query=query,
                title=item.get("title"),
                url=url,
                content=content[:3000] if content else None,
                engine="tavily",
                discovered_at=now,
                source_metadata={
                    "score": item.get("score"),
                    "published_date": item.get("published_date"),
                },
            ))

        logger.info("Tavily: query=%r → %d results", query[:60], len(results))
        return results


class FakeSearchProvider(WebSearchProvider):
    """
    Deterministic fake provider for unit tests.
    Returns a fixed list of SearchResults injected at construction time.
    Never makes network calls.
    """

    def __init__(self, results_by_query: dict[str, List[SearchResult]] | None = None):
        self._results = results_by_query or {}

    def name(self) -> str:
        return "fake"

    def search(self, query: str, run_id: str, query_id: str, max_results: int = 5) -> List[SearchResult]:
        return self._results.get(query, [])[:max_results]
