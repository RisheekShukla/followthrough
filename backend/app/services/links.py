"""Which links may be rewritten for tracking (PRD section 5).

Rules are deliberately conservative: when in doubt a link is left untouched, which only costs
a click signal. Destination reputation checks and the do-not-track list arrive on Day 6.
"""

import re
from urllib.parse import parse_qsl, urlsplit

MAX_URL_LENGTH = 2048

# Anchor text that is itself a URL or bare domain. Rewriting these makes the visible text and the
# real destination disagree, which mail clients treat as a phishing signal.
_TEXT_IS_URL = re.compile(
    r"^(?:(?:https?://|www\.)\S+|[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:[/?#]\S*)?)$",
    re.IGNORECASE,
)
_UNSUBSCRIBE = re.compile(r"unsubscribe|opt[-_]?out|email[-_]?preferences", re.IGNORECASE)

_SENSITIVE_PARAMS = frozenset(
    {
        "token", "access_token", "id_token", "refresh_token", "auth", "authkey", "code",
        "key", "apikey", "api_key", "sig", "signature", "x-amz-signature", "x-amz-credential",
        "x-goog-signature", "password", "pwd", "secret", "otp", "magic", "reset_token",
        "invite", "invitation", "session", "sessionid", "sid", "jwt", "ticket",
    }
)  # fmt: skip
_SENSITIVE_PATH = re.compile(
    r"reset[-_]?password|password[-_/]reset|magic[-_]?link|verify[-_]?email|"
    r"confirm[-_]?email|/invit(?:e|ation)s?/|/oauth/|/sso/",
    re.IGNORECASE,
)
_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.")
_LONG_OPAQUE_VALUE = re.compile(r"^[A-Za-z0-9_\-+/=.%]{64,}$")


def link_rejection(url: str, text: str | None = None) -> str | None:
    """Return why a link must not be tracked, or None if it is eligible."""
    if len(url) > MAX_URL_LENGTH:
        return "too_long"
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return "invalid_url"
    # http is accepted as well as https: Gmail's link dialog adds "http://" when the sender
    # types an address without a scheme. The reader is sent to exactly what was registered.
    if parts.scheme.lower() not in ("http", "https"):
        return "not_a_web_link"
    if not host:
        return "invalid_url"
    if parts.username or parts.password:
        return "embedded_credentials"

    if text is not None and _TEXT_IS_URL.match(text.strip()):
        return "text_is_url"
    if _UNSUBSCRIBE.search(url) or (text and _UNSUBSCRIBE.search(text)):
        return "unsubscribe"
    if _SENSITIVE_PATH.search(parts.path) or _JWT.search(url):
        return "sensitive_link"
    for name, value in parse_qsl(parts.query, keep_blank_values=True):
        if name.lower() in _SENSITIVE_PARAMS or _LONG_OPAQUE_VALUE.match(value):
            return "sensitive_link"
    return None
