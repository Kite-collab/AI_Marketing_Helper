"""
Webpage fetcher service.
Fetches HTML, extracts text, handles errors per-source with isolation.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

BOT_SHELL_MARKERS = (
    "enable javascript",
    "checking your browser",
    "just a moment",
    "verify you are human",
    "access denied",
    "please enable cookies",
)

MAX_CONTENT_BYTES = 50_000  # ~50KB per page


@dataclass
class FetchResult:
    url: str
    final_url: Optional[str]
    status: str  # fetched | snippet_only | unavailable
    content: Optional[str]
    fetch_timestamp: datetime
    error: Optional[str] = None
    content_type: Optional[str] = None


class PageFetcher:
    """
    Fetches web pages with:
    - HTTP timeouts
    - Bounded retries (transient errors only)
    - HTML text extraction
    - Per-source failure isolation
    - Content-type checks (only processes text/html)
    """

    def __init__(self):
        self._timeout = httpx.Timeout(
            connect=5.0,
            read=settings.page_fetch_timeout_seconds,
            write=5.0,
            pool=5.0,
        )

    def fetch(self, url: str, snippet: Optional[str] = None) -> FetchResult:
        """Fetch a single URL. Never raises – always returns a FetchResult."""
        now = datetime.now(timezone.utc)

        for attempt in range(settings.page_fetch_retries + 1):
            try:
                with httpx.Client(
                    timeout=self._timeout,
                    follow_redirects=True,
                    headers={
                        "User-Agent": USER_AGENT,
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "en-US,en;q=0.9",
                    },
                    max_redirects=5,
                ) as client:
                    response = client.get(url)

                content_type = response.headers.get("content-type", "")
                final_url = str(response.url)

                if response.status_code == 200:
                    if "text/html" not in content_type and "text/plain" not in content_type:
                        return FetchResult(
                            url=url,
                            final_url=final_url,
                            status="snippet_only",
                            content=snippet,
                            fetch_timestamp=now,
                            content_type=content_type,
                            error=f"Non-HTML content type: {content_type}",
                        )

                    text = self._extract_text(response.text)
                    if self._is_blocked_or_empty(text) and snippet:
                        logger.debug("Fetched %r looks JS/bot-blocked; falling back to snippet", url[:80])
                        return FetchResult(
                            url=url,
                            final_url=final_url,
                            status="snippet_only",
                            content=snippet,
                            fetch_timestamp=now,
                            content_type=content_type,
                            error="Page content blocked or JS-only; used search snippet",
                        )
                    logger.debug("Fetched %r → %d chars", url[:80], len(text))
                    return FetchResult(
                        url=url,
                        final_url=final_url,
                        status="fetched",
                        content=text[:MAX_CONTENT_BYTES],
                        fetch_timestamp=now,
                        content_type=content_type,
                    )

                elif response.status_code in (403, 401, 404, 410):
                    # Non-retryable client errors
                    return FetchResult(
                        url=url,
                        final_url=final_url,
                        status="snippet_only",
                        content=snippet,
                        fetch_timestamp=now,
                        error=f"HTTP {response.status_code}",
                    )

                else:
                    # Retryable server error
                    if attempt < settings.page_fetch_retries:
                        logger.warning("HTTP %d from %r; retrying (attempt %d)",
                                       response.status_code, url[:60], attempt + 1)
                        continue
                    return FetchResult(
                        url=url,
                        final_url=None,
                        status="unavailable",
                        content=snippet,
                        fetch_timestamp=now,
                        error=f"HTTP {response.status_code} after retries",
                    )

            except httpx.TimeoutException:
                if attempt < settings.page_fetch_retries:
                    logger.warning("Timeout fetching %r; retrying (attempt %d)", url[:60], attempt + 1)
                    continue
                return FetchResult(
                    url=url,
                    final_url=None,
                    status="unavailable",
                    content=snippet,
                    fetch_timestamp=now,
                    error="Timeout after retries",
                )
            except Exception as exc:
                return FetchResult(
                    url=url,
                    final_url=None,
                    status="unavailable",
                    content=snippet,
                    fetch_timestamp=now,
                    error=str(exc)[:200],
                )

        return FetchResult(
            url=url, final_url=None, status="unavailable",
            content=snippet, fetch_timestamp=now, error="All retries exhausted",
        )

    def _is_blocked_or_empty(self, text: str) -> bool:
        """Detect thin JS-only or anti-bot challenge pages that lack real content."""
        stripped = text.strip()
        if len(stripped) < 150:
            return True
        lower = stripped.lower()
        return len(stripped) < 1500 and any(marker in lower for marker in BOT_SHELL_MARKERS)

    def _extract_text(self, html: str) -> str:
        """Extract readable text from HTML using BeautifulSoup while preserving block boundaries."""
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, "html.parser")

            # Remove non-content / UI chrome elements and obfuscated email spans
            for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "svg", "button", "select"]):
                tag.decompose()
            for tag in soup.select(".__cf_email__, [data-cfemail]"):
                tag.decompose()

            # Preserve line breaks across block elements so adjacent review cards
            # and UI widgets do not get glued into a single sentence.
            for br in soup.find_all("br"):
                br.replace_with("\n")
            for blk in soup.find_all(["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "blockquote", "td", "th"]):
                blk.append("\n")

            text = soup.get_text(separator=" ")
            lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.splitlines()]
            return "\n".join(ln for ln in lines if ln)
        except ImportError:
            # Fallback: strip tags with regex (less accurate)
            clean = re.sub(r"<[^>]+>", " ", html)
            return re.sub(r"\s+", " ", clean).strip()
