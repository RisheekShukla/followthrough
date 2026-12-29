"""Destination reputation check through Google Safe Browsing (PRD 5).

A tracked link sends the reader through our domain first, so a link to a known phishing or
malware page must never be tracked: it would borrow our name. The check is used in two places:

- when a draft is registered: a flagged link is simply left as the sender wrote it;
- from the housekeeping sweep: links already in sent emails are re-checked, and a link that
  has since been flagged is disabled, so it ends at the neutral page.

It never blocks or delays an email in any way that matters: registration gives it a fraction
of a second and treats "no answer" as "not flagged". With no API key configured it is off.

Privacy: the link's address is sent to Google for the lookup. Nothing about the sender, the
recipient or the message goes with it.
"""

import logging
import time
from collections.abc import Iterable

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

API = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
THREAT_TYPES = [
    "MALWARE",
    "SOCIAL_ENGINEERING",
    "UNWANTED_SOFTWARE",
    "POTENTIALLY_HARMFUL_APPLICATION",
]
MAX_PER_REQUEST = 500  # the API's limit on entries in one lookup
_CACHE_SECONDS = 30 * 60
_CACHE_MAX = 5000
# url -> (flagged, checked at). Process-local; a miss only costs one more lookup.
_cache: dict[str, tuple[bool, float]] = {}


def enabled() -> bool:
    return bool(get_settings().safe_browsing_api_key)


def _lookup(urls: list[str], timeout: float) -> set[str]:
    """One call to the API. Returns the flagged urls; raises on any transport or API error."""
    settings = get_settings()
    response = httpx.post(
        API,
        params={"key": settings.safe_browsing_api_key},
        json={
            "client": {"clientId": "followthrough", "clientVersion": "1"},
            "threatInfo": {
                "threatTypes": THREAT_TYPES,
                "platformTypes": ["ANY_PLATFORM"],
                "threatEntryTypes": ["URL"],
                "threatEntries": [{"url": url} for url in urls],
            },
        },
        timeout=timeout,
    )
    response.raise_for_status()
    return {match["threat"]["url"] for match in response.json().get("matches", [])}


def unsafe_urls(urls: Iterable[str], timeout: float | None = None) -> set[str]:
    """Which of these destinations are flagged. Empty when the check is off or unavailable."""
    if not enabled():
        return set()
    now = time.monotonic()
    flagged: set[str] = set()
    unknown: list[str] = []
    for url in dict.fromkeys(urls):
        cached = _cache.get(url)
        if cached and now - cached[1] < _CACHE_SECONDS:
            if cached[0]:
                flagged.add(url)
        else:
            unknown.append(url)

    timeout = timeout or get_settings().safe_browsing_timeout_seconds
    for start in range(0, len(unknown), MAX_PER_REQUEST):
        batch = unknown[start : start + MAX_PER_REQUEST]
        try:
            bad = _lookup(batch, timeout)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            # Fail open: tracking a link we could not check is better than breaking a send,
            # and the sweep checks it again later.
            logger.warning("safe browsing lookup failed: %s", type(exc).__name__)
            continue
        if len(_cache) + len(batch) > _CACHE_MAX:
            _cache.clear()
        for url in batch:
            _cache[url] = (url in bad, now)
        flagged |= bad & set(batch)
    return flagged
